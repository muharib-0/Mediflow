from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from appointments.models import Appointment
from clinic.models import Clinic

User = get_user_model()

# Paths the frontend owns at the top level; a clinic can't take them as its slug.
RESERVED_SLUGS = {'setup', 'provider', 'admin', 'api', 'calendar', 'login', 'static', 'assets'}


class ProviderClinicSerializer(serializers.ModelSerializer):
    """What the provider sees about a customer: business facts and counts, never medical data."""

    doctors = serializers.SerializerMethodField()
    patients = serializers.SerializerMethodField()
    appointments_30_days = serializers.SerializerMethodField()
    owner_email = serializers.SerializerMethodField()

    class Meta:
        model = Clinic
        fields = [
            'id', 'name', 'slug', 'practice_type', 'status', 'contact_email', 'created_at', 'activated_at',
            'setup_code_expires_at', 'doctors', 'patients', 'appointments_30_days', 'owner_email',
        ]
        read_only_fields = ['id', 'status', 'created_at', 'activated_at', 'setup_code_expires_at']

    def validate_slug(self, value):
        value = value.lower()
        if value in RESERVED_SLUGS:
            raise serializers.ValidationError('This address is reserved. Pick another.')
        return value

    def get_doctors(self, clinic):
        return User.objects.filter(clinic=clinic, role='doctor', is_active=True).count()

    def get_patients(self, clinic):
        return User.objects.filter(clinic=clinic, role='patient', is_active=True).count()

    def get_appointments_30_days(self, clinic):
        since = timezone.localdate() - timezone.timedelta(days=30)
        return Appointment.objects.filter(clinic=clinic, availability__date__gte=since).count()

    def get_owner_email(self, clinic):
        owner = User.objects.filter(clinic=clinic).filter(role='admin').first() or \
            User.objects.filter(clinic=clinic, manages_clinic=True).first()
        return owner.email if owner else None


class SetupCodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)


class CompleteSetupSerializer(serializers.Serializer):
    """The customer's owner account, created when they redeem the setup code."""
    code = serializers.CharField(max_length=20)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=15, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': "Passwords don't match."})
        validate_password(attrs['password'], User(email=attrs['email'], first_name=attrs['first_name']))
        return attrs
