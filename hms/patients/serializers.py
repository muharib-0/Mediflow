from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from accounts.serializer import UserSerializer
from appointments.models import AppointmentPrescription
from .models import HealthMetric, PatientProfile

# A prescription counts as "active" on the dashboard for this long. There's
# no structured course length (duration is free text like "5 days"), so this
# is a deliberate, simple rule.
ACTIVE_PRESCRIPTION_WINDOW = timedelta(days=30)


class HealthMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = HealthMetric
        fields = ['id', 'date', 'weight_lbs', 'bmi']


class PatientProfileSerializer(serializers.ModelSerializer):
    # Flatten user data into the profile response for convenience
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)

    class Meta:
        model = PatientProfile
        fields = [
            'id', 'first_name', 'last_name', 'email', 'phone_number',
            'date_of_birth', 'blood_type', 'allergies',
            'chronic_conditions', 'family_history'
        ]


class PatientDashboardSerializer(serializers.ModelSerializer):
    """
    A read-only serializer to power the React Dashboard.
    It fetches the profile, recent prescriptions and metrics in ONE network request.
    """
    user_info = UserSerializer(source='user', read_only=True)
    active_medications = serializers.SerializerMethodField()
    recent_metrics = serializers.SerializerMethodField()

    class Meta:
        model = PatientProfile
        fields = [
            'id', 'user_info', 'date_of_birth', 'blood_type',
            'allergies', 'chronic_conditions', 'family_history',
            'active_medications', 'recent_metrics'
        ]

    def get_active_medications(self, profile):
        """Medications from prescriptions written in the last 30 days.

        Doctors' prescriptions (AppointmentPrescription) are the single source
        of truth. The old separate Medication table was never written to, so
        this panel was always empty.
        """
        prescriptions = AppointmentPrescription.objects.filter(
            patient=profile.user,
            created_at__gte=timezone.now() - ACTIVE_PRESCRIPTION_WINDOW,
        ).select_related('doctor').order_by('-created_at')

        medications = []
        for prescription in prescriptions:
            for index, med in enumerate(prescription.medications):
                medications.append({
                    'id': f'{prescription.id}-{index}',
                    'name': med.get('name', ''),
                    'dosage': med.get('dosage', ''),
                    'frequency': med.get('frequency', ''),
                    'duration': med.get('duration', ''),
                    'instructions': med.get('instructions', ''),
                    'prescribed_by': prescription.doctor.get_full_name(),
                    'date_prescribed': prescription.created_at.date(),
                    'appointment_id': prescription.appointment_id,
                })
        return medications

    def get_recent_metrics(self, profile):
        # Latest 6, reversed so the chart reads left to right in time order.
        metrics = profile.health_metrics.all()[:6][::-1]
        return HealthMetricSerializer(metrics, many=True).data
