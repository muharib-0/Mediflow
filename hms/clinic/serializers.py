from django.contrib.auth import get_user_model
from django.utils.text import slugify
from rest_framework import serializers

from appointments.models import PatientRecordAccess
from doctors.models import Department, DoctorProfile, FeeGrade
from doctors.serializers import DepartmentSerializer, FeeGradeSerializer
from .models import ClinicSettings

User = get_user_model()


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
    fee_grade = FeeGradeSerializer(read_only=True)
    fee_grade_id = serializers.PrimaryKeyRelatedField(
        source='fee_grade', queryset=FeeGrade.objects.all(), write_only=True, required=False, allow_null=True,
    )
    suggested_fee_grade = serializers.SerializerMethodField()
    has_completed_setup = serializers.BooleanField(read_only=True)
    # Invited, but hasn't opened the link and set a password yet.
    invite_pending = serializers.SerializerMethodField()

    class Meta:
        model = DoctorProfile
        fields = [
            'id', 'full_name', 'email', 'phone_number', 'joined', 'department', 'department_id', 'room',
            'fee_grade', 'fee_grade_id', 'suggested_fee_grade',
            'qualification', 'experience_years', 'consultation_fee', 'is_available', 'is_verified', 'verified_at',
            'has_completed_setup', 'invite_pending',
        ]
        # Approval goes through the explicit approve/revoke actions, never a
        # PATCH. The fee always comes from the grade.
        read_only_fields = [
            'id', 'full_name', 'email', 'phone_number', 'joined', 'qualification', 'experience_years',
            'consultation_fee', 'is_available', 'is_verified', 'verified_at',
        ]

    def get_suggested_fee_grade(self, doctor):
        if not doctor.has_completed_setup:
            return None  # their experience isn't filled in yet
        grade = FeeGrade.suggest_for(doctor.experience_years)
        return FeeGradeSerializer(grade).data if grade else None

    def get_invite_pending(self, doctor):
        return not doctor.user.has_usable_password()


class InviteDoctorSerializer(serializers.Serializer):
    """POST /api/manage/doctors/invite/: the admin adds a doctor and where they sit."""
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=15, required=False, allow_blank=True)
    department_id = serializers.PrimaryKeyRelatedField(source='department', queryset=Department.objects.filter(is_active=True))
    fee_grade_id = serializers.PrimaryKeyRelatedField(source='fee_grade', queryset=FeeGrade.objects.all())
    room = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Someone with this email already has a Mediflow account.')
        return value.lower()


class ManageFeeGradeSerializer(serializers.ModelSerializer):
    doctor_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = FeeGrade
        fields = ['id', 'name', 'fee', 'min_experience_years', 'display_order', 'doctor_count']


class ClinicSettingsSerializer(serializers.ModelSerializer):
    is_set_up = serializers.BooleanField(read_only=True)

    class Meta:
        model = ClinicSettings
        fields = ['name', 'practice_type', 'is_set_up']
        read_only_fields = ['practice_type', 'is_set_up']  # chosen once, in setup


class SetupSerializer(serializers.Serializer):
    """First-run choice. For a solo practice, the admin running setup becomes its doctor."""
    practice_type = serializers.ChoiceField(choices=ClinicSettings.PracticeType.choices)
    name = serializers.CharField(max_length=120)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs['practice_type'] == ClinicSettings.PracticeType.SOLO:
            user = self.context['request'].user
            if DoctorProfile.objects.exclude(user=user).exists():
                raise serializers.ValidationError({'practice_type': (
                    'A solo practice has one doctor, and this Mediflow already has other doctors. '
                    'Choose "Hospital or clinic" instead.'
                )})
            for field in ('first_name', 'last_name'):
                if not (attrs.get(field) or getattr(user, field) or '').strip():
                    raise serializers.ValidationError({field: 'Patients will see your name, so please fill it in.'})
        return attrs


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
