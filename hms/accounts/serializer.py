"""
DRF serializers for accounts.

Note: google_access_token / google_refresh_token / google_token_expiry are
intentionally never exposed here. Use `has_google_calendar_connected` (a
plain boolean) if the frontend needs to know connection status.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from doctors.models import DoctorProfile
from hms_project.tenancy import current_clinic
from patients.models import PatientProfile

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Read-only representation of the logged-in user (safe for the frontend)."""

    has_google_calendar_connected = serializers.BooleanField(read_only=True)
    has_profile = serializers.SerializerMethodField()
    # Hospital admins, and the doctor who owns a solo practice.
    is_clinic_admin = serializers.BooleanField(read_only=True)
    is_provider_staff = serializers.BooleanField(read_only=True)
    clinic_slug = serializers.SlugField(source='clinic.slug', read_only=True, default=None)

    def get_has_profile(self, user):
        """Whether the user has finished the required profile setup."""
        if user.role == User.Role.PATIENT:
            return PatientProfile.objects.filter(user=user).exists()
        if user.role == User.Role.DOCTOR:
            # A placeholder profile may be created when the setup form is first
            # opened. It is not considered complete until it has been saved.
            return DoctorProfile.objects.filter(user=user).exclude(
                qualification='Not specified'
            ).exists()
        return True

    class Meta:
        model = User
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name',
            'role', 'phone_number', 'avatar',
            'email_verified', 'has_google_calendar_connected', 'has_profile', 'is_clinic_admin',
            'is_provider_staff', 'clinic_slug', 'created_at',
        ]
        read_only_fields = ['id', 'role', 'created_at']


class RegisterSerializer(serializers.ModelSerializer):
    """Patient self-registration.

    Doctors can't sign themselves up: in a hospital the admin invites them
    (clinic/views.py), and a solo practice's doctor is the owner who ran
    first-run setup. Admins come from createsuperuser.
    """

    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    role = serializers.CharField(required=False, default=User.Role.PATIENT)

    class Meta:
        model = User
        # No username: it's generated (people log in by email, unique per clinic).
        fields = [
            'email', 'first_name', 'last_name',
            'role', 'phone_number', 'password', 'password_confirm',
        ]

    def validate_role(self, value):
        if value != User.Role.PATIENT:
            raise serializers.ValidationError(
                'Only patients can sign up here. Doctors join through an invite from their clinic.'
            )
        return value

    def validate_email(self, value):
        # Per clinic: the same person can be a patient at two clinics, with two accounts.
        if User.objects.filter(clinic=current_clinic(self.context['request']), email__iexact=value).exists():
            raise serializers.ValidationError('An account with this email already exists at this clinic.')
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs.pop('password_confirm'):
            raise serializers.ValidationError({'password_confirm': "Passwords don't match."})
        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(
            **validated_data,
            clinic=current_clinic(self.context['request']),
            username=User.objects.unique_username(validated_data['email']),
        )
        user.set_password(password)
        user.is_active = False  # activated by the email OTP (accounts/views.py)
        user.save()
        return user


class AcceptInviteSerializer(serializers.Serializer):
    """The new password for an invited doctor (the view checks the link first)."""
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True)

    def validate_password(self, value):
        validate_password(value, self.context['user'])  # similarity checks need the user
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': "Passwords don't match."})
        return attrs
