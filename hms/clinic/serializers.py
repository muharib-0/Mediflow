from django.utils.text import slugify
from rest_framework import serializers

from appointments.models import PatientRecordAccess
from doctors.models import Department, DoctorProfile
from doctors.serializers import DepartmentSerializer


class ManageDepartmentSerializer(serializers.ModelSerializer):
    """Full department editing for admins. Model validators (code format, colour
    contrast, uniqueness) run here too, so bad input is a 400, not a 500."""

    doctor_count = serializers.IntegerField(read_only=True)
    slug = serializers.SlugField(required=False)

    class Meta:
        model = Department
        fields = [
            'id', 'name', 'slug', 'code', 'color', 'patient_label', 'location', 'description',
            'is_active', 'display_order', 'doctor_count',
        ]

    def to_internal_value(self, data):
        data = data.copy()
        if isinstance(data.get('code'), str):
            data['code'] = data['code'].strip().upper()  # "drm" -> "DRM"
        if not data.get('slug') and data.get('name') and not self.instance:
            data['slug'] = slugify(data['name'])
        return super().to_internal_value(data)


class ManageDoctorSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    joined = serializers.DateTimeField(source='user.date_joined', read_only=True)
    department = DepartmentSerializer(read_only=True)
    department_id = serializers.PrimaryKeyRelatedField(
        source='department', queryset=Department.objects.all(), write_only=True, required=False, allow_null=True,
    )
    has_completed_setup = serializers.BooleanField(read_only=True)

    class Meta:
        model = DoctorProfile
        fields = [
            'id', 'full_name', 'email', 'phone_number', 'joined', 'department', 'department_id', 'room',
            'qualification', 'experience_years', 'consultation_fee', 'is_available', 'is_verified', 'verified_at',
            'has_completed_setup',
        ]
        # Approval goes through the explicit approve/revoke actions, never a PATCH.
        read_only_fields = [
            'id', 'full_name', 'email', 'phone_number', 'joined', 'qualification', 'experience_years',
            'consultation_fee', 'is_available', 'is_verified', 'verified_at',
        ]


class RecordAccessSerializer(serializers.ModelSerializer):
    doctor_name = serializers.SerializerMethodField()
    patient_name = serializers.SerializerMethodField()
    record_label = serializers.CharField(source='get_record_display', read_only=True)

    class Meta:
        model = PatientRecordAccess
        fields = ['id', 'accessed_at', 'doctor_name', 'patient_name', 'record', 'record_label', 'appointment_id']
        read_only_fields = fields

    def get_doctor_name(self, obj):
        return f'Dr. {obj.doctor.get_full_name()}' if obj.doctor_id else 'Deleted account'

    def get_patient_name(self, obj):
        return obj.patient.get_full_name() if obj.patient_id else 'Deleted account'
