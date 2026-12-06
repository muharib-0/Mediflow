"""
API views for appointments.

Booking locks the slot row (select_for_update inside transaction.atomic),
so two patients can't book the same slot. The partial unique constraint on
Appointment is the database-level backstop. Emails and calendar events are
queued only after the transaction commits (see hms_project/queue.py).
"""
import logging

from django.db import IntegrityError, models, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAppointmentOwner, IsDoctor, IsPatient
from doctors.models import Availability
from .models import Appointment, AppointmentPrescription, PatientRecordAccess
from .serializers import (
    AppointmentPrescriptionSerializer,
    AppointmentSerializer, BookAppointmentSerializer, DoctorPatientHistorySerializer,
    DoctorPatientDetailSerializer, MarkAppointmentStatusSerializer, PrescriptionInputSerializer,
)
from hms_project.queue import enqueue_on_commit
from .tasks import (
    add_appointment_to_calendars, email_booking_confirmation, email_cancellation,
    remove_appointment_from_calendars,
)

logger = logging.getLogger(__name__)

SLOT_TAKEN_MESSAGE = 'Sorry, this slot was just booked by another patient. Please choose a different slot.'


class BookAppointmentView(APIView):
    """POST /api/appointments/book/<slot_id>/  body: { "reason": "..." }"""
    permission_classes = [permissions.IsAuthenticated, IsPatient]

    def post(self, request, slot_id):
        # Only this patient's own clinic: another clinic's slot id is a 404.
        slot = get_object_or_404(
            Availability.objects.select_related('doctor', 'doctor__doctor_profile'),
            id=slot_id,
            clinic_id=request.user.clinic_id,
        )

        if not slot.is_in_future:
            return Response({'detail': 'This slot is no longer available.'}, status=status.HTTP_400_BAD_REQUEST)

        # The directory already hides these doctors, but a direct API call
        # could still target their slot ids, so the booking path checks too.
        profile = getattr(slot.doctor, 'doctor_profile', None)
        if profile is None or not profile.is_bookable:
            return Response({'detail': 'This doctor is not accepting bookings right now.'}, status=status.HTTP_400_BAD_REQUEST)

        input_serializer = BookAppointmentSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        reason = input_serializer.validated_data['reason']

        try:
            with transaction.atomic():
                locked_slot = Availability.objects.select_for_update().get(id=slot_id, clinic_id=request.user.clinic_id)

                if locked_slot.is_booked:
                    return Response({'detail': SLOT_TAKEN_MESSAGE}, status=status.HTTP_409_CONFLICT)

                locked_slot.is_booked = True
                locked_slot.save()

                appointment = Appointment.objects.create(
                    patient=request.user,
                    availability=locked_slot,
                    reason=reason,
                    status='confirmed',
                )

                # Network calls used to run here, inside the transaction,
                # while the slot row was locked: a slow Google API held the
                # lock, and a rollback left orphan calendar events behind.
                enqueue_on_commit(email_booking_confirmation, appointment.id)
                enqueue_on_commit(add_appointment_to_calendars, appointment.id)

        except IntegrityError:
            # Safety net: the unique_active_appointment_per_slot constraint
            # rejected a second live booking for this slot.
            return Response({'detail': SLOT_TAKEN_MESSAGE}, status=status.HTTP_409_CONFLICT)

        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)


class MyAppointmentsView(generics.ListAPIView):
    """GET /api/appointments/mine/ — works for both roles, scoped to the caller."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        user = self.request.user
        # Chronological: the model's default ordering is by booking time, which
        # put a newly booked earlier visit below later ones.
        base = Appointment.objects.select_related(
            'patient', 'availability', 'availability__doctor',
            'availability__doctor__doctor_profile__department', 'prescription',
        ).order_by(
            'availability__date', 'availability__start_time',
        )
        if user.is_doctor:
            return base.filter(availability__doctor=user)
        return base.filter(patient=user)


class PatientCareHistoryView(generics.ListAPIView):
    """GET /api/appointments/care-history/ -- the patient's past checkups."""

    permission_classes = [permissions.IsAuthenticated, IsPatient]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        now = timezone.localtime()
        has_ended = (
            models.Q(availability__date__lt=now.date())
            | models.Q(
                availability__date=now.date(),
                availability__end_time__lte=now.time(),
            )
        )
        return Appointment.objects.filter(
            has_ended,
            patient=self.request.user,
        ).exclude(
            status__in=['cancelled', 'no_show'],
        ).select_related(
            'availability',
            'availability__doctor',
            'prescription',
        ).order_by('-availability__date', '-availability__start_time')


class DoctorPatientHistoryListView(generics.ListAPIView):
    """GET /api/appointments/patient-history/ -- doctor's clinical history."""

    permission_classes = [permissions.IsAuthenticated, IsDoctor]
    serializer_class = DoctorPatientHistorySerializer

    def get_queryset(self):
        queryset = Appointment.objects.filter(
            availability__doctor=self.request.user,
        ).exclude(
            status__in=['cancelled', 'no_show'],
        ).select_related(
            'patient', 'availability', 'availability__doctor', 'prescription',
        ).order_by('-availability__date', '-availability__start_time')

        patient = self.request.query_params.get('patient', '').strip()
        status_filter = self.request.query_params.get('status', '').strip()
        date_from = self.request.query_params.get('date_from', '').strip()
        date_to = self.request.query_params.get('date_to', '').strip()

        if patient:
            queryset = queryset.filter(
                patient__first_name__icontains=patient,
            ) | queryset.filter(
                patient__last_name__icontains=patient,
            ) | queryset.filter(
                patient__email__icontains=patient,
            )
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if date_from:
            queryset = queryset.filter(availability__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(availability__date__lte=date_to)

        return queryset.distinct()


class AppointmentDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated, IsAppointmentOwner]
    serializer_class = AppointmentSerializer
    queryset = Appointment.objects.select_related('patient', 'availability', 'availability__doctor')


def get_treating_appointment(request, appointment_id):
    """The appointment that justifies a doctor seeing this patient's medical data.

    It must be booked with the requesting doctor and not cancelled: a
    cancelled booking is not a care relationship, so it must not unlock
    anything. Any other case is a 404, so callers can't probe which
    appointment ids exist.
    """
    return get_object_or_404(
        Appointment.objects.select_related('patient', 'availability', 'availability__doctor')
        .exclude(status='cancelled'),
        id=appointment_id,
        availability__doctor=request.user,
    )


def log_record_access(request, appointment, record):
    PatientRecordAccess.objects.create(
        clinic_id=appointment.clinic_id, doctor=request.user, patient=appointment.patient,
        appointment=appointment, record=record,
    )


class AppointmentPatientDetailView(APIView):
    """Doctors may view medical details only for patients booked with them."""
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def get(self, request, appointment_id):
        appointment = get_treating_appointment(request, appointment_id)
        log_record_access(request, appointment, PatientRecordAccess.Record.PROFILE)
        return Response(DoctorPatientDetailSerializer(appointment).data)


class MarkAppointmentStatusView(APIView):
    """POST /api/appointments/<id>/status/  body: { "status": "checked_in|in_progress|completed|no_show", "notes": "..." }

    Doctor-only. The appointment lifecycle supports being checked in before
    consultation, then set to ongoing/in-progress, and finally completed or no-show.
    """
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def post(self, request, appointment_id):
        serializer = MarkAppointmentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data['status']
        notes = serializer.validated_data['notes']

        with transaction.atomic():
            # Lock the row so two quick clicks can't both pass the check below.
            appointment = get_object_or_404(
                Appointment.objects.select_for_update(of=('self',)).select_related('availability', 'availability__doctor'),
                id=appointment_id,
                availability__doctor=request.user,
            )
            error = appointment.transition_error(new_status)
            if error:
                return Response({'detail': error}, status=status.HTTP_400_BAD_REQUEST)

            appointment.status = new_status
            if notes:
                appointment.notes = notes
            appointment.save(update_fields=['status', 'notes', 'updated_at'])

        return Response(AppointmentSerializer(appointment).data)


class AppointmentPrescriptionView(APIView):
    """POST creates, PUT replaces the prescription for a visit: /api/appointments/<id>/prescription/

    Doctor-only, for their own appointments once the patient has checked in.
    """
    permission_classes = [permissions.IsAuthenticated, IsDoctor]
    not_prescribable = 'A prescription can only be written once the patient has checked in.'

    def get_appointment(self, request, appointment_id):
        return get_object_or_404(
            Appointment.objects.select_related('patient', 'availability', 'availability__doctor'),
            id=appointment_id,
            availability__doctor=request.user,
        )

    def validated(self, request):
        # Input used to be saved raw: a non-string diagnosis was a 500, and a
        # malformed medication list was stored and then broke every later read
        # of this patient's appointments.
        serializer = PrescriptionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def put(self, request, appointment_id):
        """Correct an existing prescription (e.g. a dosage typo). updated_at records when."""
        appointment = self.get_appointment(request, appointment_id)
        if appointment.status not in Appointment.PRESCRIBABLE_STATUSES:
            return Response({'detail': self.not_prescribable}, status=status.HTTP_400_BAD_REQUEST)
        data = self.validated(request)

        prescription = AppointmentPrescription.objects.filter(appointment=appointment).first()
        if prescription is None:
            return Response({'detail': 'There is no prescription to update yet.'}, status=status.HTTP_404_NOT_FOUND)
        for field, value in data.items():
            setattr(prescription, field, value)
        prescription.save(update_fields=[*data.keys(), 'updated_at'])
        return Response(AppointmentPrescriptionSerializer(prescription).data)

    def post(self, request, appointment_id):
        appointment = self.get_appointment(request, appointment_id)
        if appointment.status not in Appointment.PRESCRIBABLE_STATUSES:
            return Response({'detail': self.not_prescribable}, status=status.HTTP_400_BAD_REQUEST)
        data = self.validated(request)

        try:
            with transaction.atomic():
                prescription = AppointmentPrescription.objects.create(
                    appointment=appointment,
                    doctor=request.user,
                    patient=appointment.patient,
                    **data,
                )
        except IntegrityError:
            return Response(
                {'detail': 'This appointment already has a prescription. Use PUT to update it.'},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(AppointmentPrescriptionSerializer(prescription).data, status=status.HTTP_201_CREATED)


class PatientAppointmentHistoryView(APIView):
    """GET /api/appointments/<id>/history/ shows the patient's earlier visits with this doctor.

    Scoped to the requesting doctor's own visits. Sharing records across
    doctors needs patient consent, which the app doesn't model yet, so it
    isn't allowed.
    """
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def get(self, request, appointment_id):
        appointment = get_treating_appointment(request, appointment_id)
        log_record_access(request, appointment, PatientRecordAccess.Record.HISTORY)

        now = timezone.localtime()
        history = Appointment.objects.filter(
            patient=appointment.patient,
            availability__doctor=request.user,
        ).filter(
            # Only visits that have already started; upcoming ones aren't history.
            models.Q(availability__date__lt=now.date())
            | models.Q(availability__date=now.date(), availability__start_time__lte=now.time())
        ).exclude(
            pk=appointment.pk,  # "history" means the other visits, not this one
        ).exclude(
            status='cancelled',
        ).select_related('availability', 'availability__doctor', 'prescription').order_by(
            '-availability__date', '-availability__start_time',
        )

        data = []
        for past_appointment in history:
            prescription = getattr(past_appointment, 'prescription', None)
            data.append({
                'appointment_id': past_appointment.id,
                'date': past_appointment.date,
                'start_time': past_appointment.start_time,
                'end_time': past_appointment.end_time,
                'status': past_appointment.status,
                'reason': past_appointment.reason,
                'notes': past_appointment.notes,
                'diagnosis': prescription.diagnosis if prescription else '',
                'prescription': {
                    'id': prescription.id,
                    'diagnosis': prescription.diagnosis,
                    'notes': prescription.notes,
                    'medications': prescription.medications,
                } if prescription else None,
            })

        return Response({
            'patient_name': appointment.patient.get_full_name(),
            'history': data,
        })


class CancelAppointmentView(APIView):
    """POST /api/appointments/<id>/cancel/ -- by the patient or by the doctor."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, appointment_id):
        with transaction.atomic():
            # Filtering by owner makes other people's appointments a 404 (no
            # probing ids). Locking the row stops a double click from
            # cancelling (and emailing) twice.
            appointment = get_object_or_404(
                Appointment.objects.select_for_update(of=('self',))
                .select_related('availability', 'availability__doctor')
                .filter(models.Q(patient=request.user) | models.Q(availability__doctor=request.user)),
                id=appointment_id,
            )
            if not appointment.can_be_cancelled:
                return Response(
                    {'detail': 'Only a confirmed appointment that has not started yet can be cancelled.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            appointment.cancel()
            enqueue_on_commit(email_cancellation, appointment.id)
            enqueue_on_commit(remove_appointment_from_calendars, appointment.id)
        return Response(AppointmentSerializer(appointment).data)
