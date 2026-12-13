"""Admin portal API (/api/manage/). Every view requires a clinic admin and only
ever touches that admin's own clinic (current_clinic(request))."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.invites import invite_link
from accounts.permissions import IsClinicAdmin
from accounts.tasks import send_doctor_invite_email
from appointments.models import Appointment, PatientRecordAccess
from doctors.models import Department, DoctorProfile, FeeGrade
from hms_project.queue import enqueue_on_commit
from hms_project.tenancy import current_clinic
from .serializers import (
    ClinicInfoSerializer, ClinicSettingsSerializer, InviteDoctorSerializer, ManageDepartmentSerializer,
    ManageDoctorSerializer, ManageFeeGradeSerializer, RecordAccessSerializer,
)

ADMIN_ONLY = [IsClinicAdmin]
User = get_user_model()


def send_invite(doctor_user):
    """(Re)issue the invite link. Resetting the unusable password kills any older link."""
    doctor_user.set_unusable_password()
    doctor_user.save(update_fields=['password'])
    clinic_name = doctor_user.clinic.name
    enqueue_on_commit(
        send_doctor_invite_email, doctor_user.email, f'Dr. {doctor_user.get_full_name()}', clinic_name,
        invite_link(doctor_user),
    )


class OverviewView(APIView):
    """GET /api/manage/overview/ -- the numbers on the admin home screen."""
    permission_classes = ADMIN_ONLY

    def get(self, request):
        clinic = current_clinic(request)
        today = timezone.localdate()
        week_end = today + timedelta(days=6)
        month_ago = today - timedelta(days=30)
        appointments = Appointment.objects.filter(clinic=clinic)
        live = appointments.exclude(status='cancelled')
        doctors = DoctorProfile.objects.filter(user__clinic=clinic)

        upcoming_by_department = (
            Department.objects.filter(clinic=clinic, is_active=True)
            .annotate(upcoming=Count(
                'doctors__user__availability_slots__appointments',
                filter=Q(doctors__user__availability_slots__date__range=(today, week_end))
                & ~Q(doctors__user__availability_slots__appointments__status='cancelled'),
            ))
            .values('id', 'code', 'name', 'color', 'upcoming')
        )

        return Response({
            'pending_doctors': doctors.filter(is_verified=False).count(),
            'active_doctors': doctors.filter(is_verified=True, is_available=True).count(),
            'patients': User.objects.filter(clinic=clinic, role='patient', is_active=True).count(),
            'departments': Department.objects.filter(clinic=clinic, is_active=True).count(),
            'appointments_today': live.filter(availability__date=today).count(),
            'appointments_next_7_days': live.filter(availability__date__range=(today, week_end)).count(),
            'no_shows_30_days': appointments.filter(status='no_show', availability__date__gte=month_ago).count(),
            'cancellations_30_days': appointments.filter(
                status='cancelled', cancelled_at__date__gte=month_ago,
            ).count(),
            'upcoming_by_department': list(upcoming_by_department),
        })


class ManageDoctorViewSet(viewsets.mixins.ListModelMixin, viewsets.mixins.RetrieveModelMixin,
                          viewsets.mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """/api/manage/doctors/  ?status=pending|approved  &search=

    PATCH sets department / room. Approval uses the approve/revoke actions.
    """
    permission_classes = ADMIN_ONLY
    serializer_class = ManageDoctorSerializer
    http_method_names = ['get', 'patch', 'post', 'head', 'options']

    def get_queryset(self):
        queryset = (
            DoctorProfile.objects.filter(user__clinic=current_clinic(self.request))
            .select_related('user', 'department', 'fee_grade')
            .order_by('is_verified', '-user__date_joined')
        )
        doctor_status = self.request.query_params.get('status')
        if doctor_status == 'pending':
            queryset = queryset.filter(is_verified=False)
        elif doctor_status == 'approved':
            queryset = queryset.filter(is_verified=True)
        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search)
                | Q(user__email__icontains=search) | Q(qualification__icontains=search)
            )
        return queryset

    @action(detail=False, methods=['post'])
    def invite(self, request):
        """Hospital mode: the admin adds a doctor; they get an email link to set a password.

        Invited doctors are approved by being invited (the admin already knows
        them), but patients only see them once they've finished their profile.
        """
        clinic = current_clinic(request)
        if clinic.is_solo:
            return Response({'detail': 'A solo practice has just one doctor.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = InviteDoctorSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            user = User.objects.create(
                clinic=clinic, email=data['email'], username=User.objects.unique_username(data['email']),
                first_name=data['first_name'], last_name=data['last_name'],
                phone_number=data.get('phone_number', ''), role=User.Role.DOCTOR,
                is_active=False,  # until they accept
            )
            doctor = DoctorProfile.objects.create(
                user=user, department=data['department'], fee_grade=data['fee_grade'], room=data.get('room', ''),
                qualification='Not specified',  # the doctor fills this in on first login
                is_verified=True, verified_at=timezone.now(),
            )
            send_invite(user)
        return Response(self.get_serializer(doctor).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='resend-invite')
    def resend_invite(self, request, pk=None):
        doctor = self.get_object()
        if doctor.user.has_usable_password():
            return Response({'detail': 'This doctor has already accepted the invite.'}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            send_invite(doctor.user)
        return Response(self.get_serializer(doctor).data)

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        doctor = self.get_object()
        if not doctor.has_completed_setup:
            # The qualification is the credential the admin is checking.
            return Response(
                {'detail': "This doctor hasn't filled in their qualification yet, so there is nothing to check."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not doctor.department_id:
            return Response(
                {'detail': 'Assign a department before approving, so patients can find this doctor.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not doctor.fee_grade_id and not current_clinic(request).is_solo:
            return Response(
                {'detail': 'Pick a fee grade before approving, so patients see the right fee.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not doctor.is_verified:
            doctor.is_verified = True
            doctor.verified_at = timezone.now()
            doctor.save(update_fields=['is_verified', 'verified_at'])
        return Response(self.get_serializer(doctor).data)

    @action(detail=True, methods=['post'])
    def revoke(self, request, pk=None):
        doctor = self.get_object()
        doctor.is_verified = False
        doctor.verified_at = None
        doctor.save(update_fields=['is_verified', 'verified_at'])
        return Response(self.get_serializer(doctor).data)


class ManageDepartmentViewSet(viewsets.ModelViewSet):
    """/api/manage/departments/ -- all departments, including inactive ones."""
    permission_classes = ADMIN_ONLY
    serializer_class = ManageDepartmentSerializer
    pagination_class = None

    def get_queryset(self):
        return (
            Department.objects.filter(clinic=current_clinic(self.request))
            .annotate(doctor_count=Count('doctors')).order_by('display_order', 'name')
        )

    def perform_create(self, serializer):
        serializer.save(clinic=current_clinic(self.request))

    def destroy(self, request, *args, **kwargs):
        department = self.get_object()
        if department.doctors.exists():
            return Response(
                {'detail': 'This department still has doctors. Move them to another department, '
                           'or deactivate the department instead.'},
                status=status.HTTP_409_CONFLICT,
            )
        department.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RecordAccessLogView(generics.ListAPIView):
    """GET /api/manage/audit/ -- who viewed which patient's medical data, newest first."""
    permission_classes = ADMIN_ONLY
    serializer_class = RecordAccessSerializer
    def get_queryset(self):
        return (
            PatientRecordAccess.objects.filter(clinic=current_clinic(self.request))
            .select_related('doctor', 'patient').order_by('-accessed_at')
        )


class ManageFeeGradeViewSet(viewsets.ModelViewSet):
    """/api/manage/fee-grades/ -- the fee bands doctors are assigned to (hospital mode)."""
    permission_classes = ADMIN_ONLY
    serializer_class = ManageFeeGradeSerializer
    pagination_class = None

    def get_queryset(self):
        return (
            FeeGrade.objects.filter(clinic=current_clinic(self.request))
            .annotate(doctor_count=Count('doctors')).order_by('display_order', 'fee', 'name')
        )

    def perform_create(self, serializer):
        serializer.save(clinic=current_clinic(self.request))

    def destroy(self, request, *args, **kwargs):
        grade = self.get_object()
        if grade.doctors.exists():
            return Response(
                {'detail': 'Doctors are on this grade. Move them to another grade first.'},
                status=status.HTTP_409_CONFLICT,
            )
        grade.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClinicInfoView(APIView):
    """GET /api/clinic/ -- public: the clinic in the X-Clinic header, for branding and
    hospital-vs-solo behaviour. 404 (from the middleware) if there's no such clinic."""
    permission_classes = [permissions.AllowAny]
    # Public info: don't even read the Authorization header. Otherwise an
    # expired token in the browser turns this into a 401 and the app falls
    # back to the wrong practice type until the page is reloaded.
    authentication_classes = []

    def get(self, request):
        return Response(ClinicInfoSerializer(current_clinic(request)).data)


class SettingsView(APIView):
    """GET/PATCH /api/manage/settings/ -- the clinic's name. Address and type are set by the provider."""
    permission_classes = ADMIN_ONLY

    def get(self, request):
        return Response(ClinicSettingsSerializer(current_clinic(request)).data)

    def patch(self, request):
        serializer = ClinicSettingsSerializer(current_clinic(request), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
