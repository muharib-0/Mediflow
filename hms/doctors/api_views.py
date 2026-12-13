from datetime import datetime, timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsDoctor
from hms_project.tenancy import current_clinic
from appointments.models import Appointment
from appointments.serializers import AppointmentSerializer
from .models import Availability, Department, DoctorProfile
from .serializers import (
    AvailabilitySerializer, BulkAvailabilitySerializer, DepartmentSerializer, DoctorProfileSerializer,
    PublicDoctorProfileSerializer,
)


def bookable_doctors(clinic):
    """The clinic's doctors patients may see and book: approved, accepting
    patients, with an active account and a finished profile (an invited doctor
    who hasn't set up yet has only the "Not specified" placeholder)."""
    return (
        DoctorProfile.objects.filter(user__clinic=clinic, is_verified=True, is_available=True, user__is_active=True)
        .exclude(qualification='Not specified')
        .select_related('user', 'department')
    )


class DepartmentListView(generics.ListAPIView):
    """GET /api/departments/ -- the clinic's active departments (small list, not paginated)."""
    serializer_class = DepartmentSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        return Department.objects.filter(clinic=current_clinic(self.request), is_active=True)


class DoctorListView(generics.ListAPIView):
    """GET /api/doctors/ lists available doctors for patient browsing."""
    serializer_class = PublicDoctorProfileSerializer
    permission_classes = [permissions.AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.user.is_authenticated and request.user.is_doctor:
            raise PermissionDenied('Doctors cannot browse the doctor directory.')

    def get_queryset(self):
        queryset = bookable_doctors(current_clinic(self.request))
        department = self.request.query_params.get('department')  # department slug
        search = self.request.query_params.get('search')

        if department:
            queryset = queryset.filter(department__slug=department, department__is_active=True)

        if search:
            queryset = queryset.filter(
                Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(qualification__icontains=search)
                | Q(bio__icontains=search)
                | Q(department__name__icontains=search)
                | Q(department__patient_label__icontains=search)  # "skin" finds Dermatology
            )

        return queryset.order_by('user__first_name', 'user__last_name', 'id')


class DoctorDetailView(generics.RetrieveAPIView):
    """GET /api/doctors/<id>/ returns a doctor's public profile."""
    serializer_class = PublicDoctorProfileSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return bookable_doctors(current_clinic(self.request))

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.user.is_authenticated and request.user.is_doctor:
            raise PermissionDenied('Doctors cannot view other doctor profiles.')


class MyDoctorProfileView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/doctors/me/profile/ for the logged-in doctor."""
    serializer_class = DoctorProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def get_object(self):
        profile, _ = DoctorProfile.objects.get_or_create(
            user=self.request.user,
            defaults={'qualification': 'Not specified'},
        )
        return profile


class DoctorDashboardView(APIView):
    """GET /api/doctors/dashboard/ returns doctor dashboard stats as JSON."""
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def get(self, request):
        today = timezone.localdate()
        appointments = Appointment.objects.filter(
            availability__doctor=request.user,
            status='confirmed',
        )
        upcoming = appointments.filter(
            availability__date__gte=today,
        ).select_related('patient', 'availability').order_by(
            'availability__date',
            'availability__start_time',
        )[:5]

        booked_slots = appointments.filter(
            availability__date__gte=today,
        ).select_related('patient', 'availability').order_by(
            'availability__date', 'availability__start_time',
        )[:10]

        return Response({
            'total_slots': Availability.objects.filter(doctor=request.user).count(),
            'available_slots': Availability.objects.filter(
                doctor=request.user,
                is_booked=False,
                date__gte=today,
            ).count(),
            'total_patients': appointments.values('patient').distinct().count(),
            'upcoming_appointments': AppointmentSerializer(upcoming, many=True).data,
            'booked_slots': AppointmentSerializer(booked_slots, many=True).data,
        })


class MyAvailabilityListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/doctors/me/availability/ for doctor-owned slots."""
    serializer_class = AvailabilitySerializer
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def get_queryset(self):
        # Slots that are still running or upcoming; past ones aren't actionable.
        return Availability.objects.filter(doctor=self.request.user).not_ended()

    def perform_create(self, serializer):
        try:
            serializer.save(doctor=self.request.user)
        except DjangoValidationError as exc:
            # A second check is still needed if another request inserts an
            # overlapping slot after serializer validation has completed.
            raise ValidationError({
                'non_field_errors': (
                    exc.message_dict.get('__all__', exc.messages)
                    if hasattr(exc, 'error_dict')
                    else exc.messages
                ),
            })

class MyAvailabilityListBulkCreateView(APIView):
    """Generate doctor-owned slots from one selected date and time range."""
    permission_classes = [permissions.IsAuthenticated, IsDoctor]

    def post(self, request):
        serializer = BulkAvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        current_start = datetime.combine(data['date'], data['start_time'])
        range_end = datetime.combine(data['date'], data['end_time'])
        duration = timedelta(minutes=data['slot_duration'])
        created_count = 0
        skipped_count = 0
        errors = []

        while current_start + duration <= range_end:
            slot = Availability(
                doctor=request.user,
                date=data['date'],
                start_time=current_start.time(),
                end_time=(current_start + duration).time(),
            )
            try:
                slot.save()
                created_count += 1
            except (DjangoValidationError, IntegrityError) as exc:
                # Existing or overlapping slots should not prevent the rest of
                # the selected range from being created.
                skipped_count += 1
                errors.append({
                    'start_time': current_start.strftime('%H:%M'),
                    'detail': str(exc),
                })
            current_start += duration

        return Response({
            'created_count': created_count,
            'skipped_count': skipped_count,
            'errors': errors,
        }, status=201)

        
class MyAvailabilityDetailView(generics.RetrieveDestroyAPIView):
    """GET/DELETE /api/doctors/me/availability/<id>/ for doctor-owned slots."""
    serializer_class = AvailabilitySerializer
    permission_classes = [permissions.IsAuthenticated, IsDoctor]
    in_use_message = 'This slot has a booking or appointment history, so it cannot be deleted.'

    def get_queryset(self):
        return Availability.objects.filter(doctor=self.request.user)

    def destroy(self, request, *args, **kwargs):
        slot = self.get_object()  # 404 for another doctor's slot
        with transaction.atomic():
            # Same row lock the booking code takes, so a patient can't book
            # this slot between the check below and the delete.
            slot = Availability.objects.select_for_update().get(pk=slot.pk)
            if slot.is_booked or slot.appointments.exists():
                return Response({'detail': self.in_use_message}, status=status.HTTP_409_CONFLICT)
            try:
                slot.delete()
            except ProtectedError:
                return Response({'detail': self.in_use_message}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublicAvailabilityListView(generics.ListAPIView):
    """GET /api/doctors/availability/ lists future open slots."""
    serializer_class = AvailabilitySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        # Only slots that are genuinely still bookable. This is a read: expired
        # slots are filtered out here and deleted by the nightly cleanup task.
        queryset = Availability.objects.not_started().filter(
            clinic=current_clinic(self.request),
            is_booked=False,
            doctor__doctor_profile__is_available=True,
            doctor__doctor_profile__is_verified=True,
        ).select_related('doctor', 'doctor__doctor_profile')
        doctor_id = self.request.query_params.get('doctor_id')

        if doctor_id:
            # `doctor` on Availability is a FK to the User model. The related
            # DoctorProfile is accessible as `doctor.doctor_profile` (OneToOne),
            # so filter by the profile's PK using `doctor__doctor_profile__pk`.
            queryset = queryset.filter(doctor__doctor_profile__pk=doctor_id)

        return queryset.order_by('date', 'start_time')
