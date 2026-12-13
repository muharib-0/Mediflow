"""API views for the logged-in patient's own profile, dashboard and health metrics.

Every view is patient-only (IsPatient) and scoped to request.user.
"""
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response

from accounts.permissions import IsPatient
from .models import HealthMetric, PatientProfile
from .serializers import HealthMetricSerializer, PatientDashboardSerializer, PatientProfileSerializer

PATIENT_ONLY = [permissions.IsAuthenticated, IsPatient]


class PatientProfileViewSet(viewsets.ModelViewSet):
    serializer_class = PatientProfileSerializer
    permission_classes = PATIENT_ONLY

    def get_queryset(self):
        return PatientProfile.objects.filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        # The setup form always POSTs; if the profile exists, treat it as an update.
        profile = PatientProfile.objects.filter(user=request.user).first()
        if profile:
            serializer = self.get_serializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PatientDashboardView(generics.RetrieveAPIView):
    """GET /api/patients/dashboard/ -- profile, recent prescriptions and metrics in one request."""
    serializer_class = PatientDashboardSerializer
    permission_classes = PATIENT_ONLY

    def get_object(self):
        profile, _ = PatientProfile.objects.get_or_create(user=self.request.user)
        return profile


class HealthMetricViewSet(viewsets.ModelViewSet):
    """GET/POST /api/patients/metrics/ -- the patient's weight and BMI log."""
    serializer_class = HealthMetricSerializer
    permission_classes = PATIENT_ONLY

    def get_queryset(self):
        return HealthMetric.objects.filter(patient__user=self.request.user)

    def perform_create(self, serializer):
        # get_or_create: logging a metric before finishing profile setup used to be a 500.
        profile, _ = PatientProfile.objects.get_or_create(user=self.request.user)
        serializer.save(patient=profile)
