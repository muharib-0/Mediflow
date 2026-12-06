"""Admin portal API (/api/manage/). Every view requires a clinic admin."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsClinicAdmin
from appointments.models import Appointment, PatientRecordAccess
from doctors.models import Department, DoctorProfile
from .serializers import ManageDepartmentSerializer, ManageDoctorSerializer, RecordAccessSerializer

ADMIN_ONLY = [IsClinicAdmin]


class OverviewView(APIView):
    """GET /api/manage/overview/ -- the numbers on the admin home screen."""
    permission_classes = ADMIN_ONLY

    def get(self, request):
        today = timezone.localdate()
        week_end = today + timedelta(days=6)
        month_ago = today - timedelta(days=30)
        live = Appointment.objects.exclude(status='cancelled')

        upcoming_by_department = (
            Department.objects.filter(is_active=True)
            .annotate(upcoming=Count(
                'doctors__user__availability_slots__appointments',
                filter=Q(doctors__user__availability_slots__date__range=(today, week_end))
                & ~Q(doctors__user__availability_slots__appointments__status='cancelled'),
            ))
            .values('id', 'code', 'name', 'color', 'upcoming')
        )

        return Response({
            'pending_doctors': DoctorProfile.objects.filter(is_verified=False).count(),
            'active_doctors': DoctorProfile.objects.filter(is_verified=True, is_available=True).count(),
            'patients': get_user_model().objects.filter(role='patient', is_active=True).count(),
            'departments': Department.objects.filter(is_active=True).count(),
            'appointments_today': live.filter(availability__date=today).count(),
            'appointments_next_7_days': live.filter(availability__date__range=(today, week_end)).count(),
            'no_shows_30_days': Appointment.objects.filter(status='no_show', availability__date__gte=month_ago).count(),
            'cancellations_30_days': Appointment.objects.filter(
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
        queryset = DoctorProfile.objects.select_related('user', 'department').order_by('is_verified', '-user__date_joined')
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
        return Department.objects.annotate(doctor_count=Count('doctors')).order_by('display_order', 'name')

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
    queryset = PatientRecordAccess.objects.select_related('doctor', 'patient').order_by('-accessed_at')
