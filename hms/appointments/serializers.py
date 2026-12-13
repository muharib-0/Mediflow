from datetime import date

from rest_framework import serializers

from doctors.serializers import DepartmentSerializer
from .models import Appointment, AppointmentPrescription
from patients.models import PatientProfile


class MedicationEntrySerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    dosage = serializers.CharField(max_length=50)
    frequency = serializers.CharField(max_length=100)
    duration = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    instructions = serializers.CharField(max_length=200, required=False, allow_blank=True, default='')


class AppointmentPrescriptionSerializer(serializers.ModelSerializer):
    medications = MedicationEntrySerializer(many=True)

    class Meta:
        model = AppointmentPrescription
        fields = [
            'id',
            'appointment',
            'doctor',
            'patient',
            'diagnosis',
            'notes',
            'medications',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'doctor', 'patient', 'created_at', 'updated_at']


class AppointmentSerializer(serializers.ModelSerializer):
    """Read serializer — used for both the patient's and doctor's appointment lists."""

    doctor_name = serializers.SerializerMethodField()
    patient_name = serializers.CharField(source='patient.get_full_name', read_only=True)
    date = serializers.DateField(read_only=True)
    start_time = serializers.TimeField(read_only=True)
    end_time = serializers.TimeField(read_only=True)
    prescription = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()
    room = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            'id', 'status', 'reason', 'notes',
            'doctor_name', 'patient_name', 'date', 'start_time', 'end_time',
            'department', 'room', 'prescription',
            'created_at', 'cancelled_at',
        ]
        read_only_fields = fields

    def get_doctor_name(self, obj):
        return f"Dr. {obj.doctor.get_full_name()}"

    def _doctor_profile(self, obj):
        return getattr(obj.availability.doctor, 'doctor_profile', None)

    def get_department(self, obj):
        profile = self._doctor_profile(obj)
        return DepartmentSerializer(profile.department).data if profile and profile.department_id else None

    def get_room(self, obj):
        profile = self._doctor_profile(obj)
        return profile.room if profile else ''

    def get_prescription(self, obj):
        prescription = getattr(obj, 'prescription', None)
        if not prescription:
            return None
        return AppointmentPrescriptionSerializer(prescription).data


class DoctorPatientHistorySerializer(serializers.ModelSerializer):
    """Clinical history rows scoped to the requesting doctor."""

    patient_name = serializers.CharField(source='patient.get_full_name', read_only=True)
    patient_email = serializers.EmailField(source='patient.email', read_only=True)
    date = serializers.DateField(read_only=True)
    start_time = serializers.TimeField(read_only=True)
    end_time = serializers.TimeField(read_only=True)
    prescription = AppointmentPrescriptionSerializer(read_only=True)

    class Meta:
        model = Appointment
        fields = [
            'id', 'patient_name', 'patient_email', 'date', 'start_time', 'end_time',
            'status', 'reason', 'notes', 'prescription',
        ]
        read_only_fields = fields


class BookAppointmentSerializer(serializers.Serializer):
    """Input for POST /api/appointments/book/<slot_id>/ — the slot itself
    comes from the URL, this just carries the patient-supplied reason."""

    reason = serializers.CharField(required=False, allow_blank=True, default='', max_length=1000)


class MarkAppointmentStatusSerializer(serializers.Serializer):
    """Input for POST /api/appointments/<id>/status/ — doctor-only.

    'confirmed' isn't accepted: statuses only move forward (see
    Appointment.ALLOWED_TRANSITIONS).
    """

    status = serializers.ChoiceField(choices=['checked_in', 'in_progress', 'completed', 'no_show'])
    notes = serializers.CharField(required=False, allow_blank=True, default='', max_length=5000)


class PrescriptionInputSerializer(serializers.Serializer):
    """Input for POST /api/appointments/<id>/prescription/."""

    diagnosis = serializers.CharField(required=False, allow_blank=True, default='', max_length=2000, trim_whitespace=True)
    notes = serializers.CharField(required=False, allow_blank=True, default='', max_length=5000, trim_whitespace=True)
    medications = MedicationEntrySerializer(many=True, required=False, default=list)

    def validate(self, attrs):
        if not (attrs['diagnosis'] or attrs['notes'] or attrs['medications']):
            raise serializers.ValidationError('Provide at least a diagnosis, notes, or one medication.')
        return attrs


class DoctorPatientDetailSerializer(serializers.Serializer):
    """Medical-profile data a doctor may view for an appointment they own."""

    appointment_id = serializers.IntegerField(source='id', read_only=True)
    patient_name = serializers.CharField(source='patient.get_full_name', read_only=True)
    email = serializers.EmailField(source='patient.email', read_only=True)
    phone_number = serializers.CharField(source='patient.phone_number', read_only=True)
    age = serializers.SerializerMethodField()
    blood_type = serializers.SerializerMethodField()
    allergies = serializers.SerializerMethodField()
    family_history = serializers.SerializerMethodField()
    chronic_conditions = serializers.SerializerMethodField()

    def profile_for(self, appointment):
        return PatientProfile.objects.filter(user=appointment.patient).first()

    def get_age(self, appointment):
        profile = self.profile_for(appointment)
        if not profile or not profile.date_of_birth:
            return None
        today = date.today()
        return today.year - profile.date_of_birth.year - (
            (today.month, today.day) < (profile.date_of_birth.month, profile.date_of_birth.day)
        )

    def get_blood_type(self, appointment):
        profile = self.profile_for(appointment)
        return profile.blood_type if profile else 'Unknown'

    def get_allergies(self, appointment):
        profile = self.profile_for(appointment)
        return profile.allergies if profile else []

    def get_family_history(self, appointment):
        profile = self.profile_for(appointment)
        return profile.family_history if profile and profile.family_history else ''

    def get_chronic_conditions(self, appointment):
        profile = self.profile_for(appointment)
        return profile.chronic_conditions if profile else []