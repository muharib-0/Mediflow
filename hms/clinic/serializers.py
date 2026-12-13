"""Clinic admin portal serializers. Everything is scoped to the admin's own clinic:
related ids (department, fee grade) are looked up in that clinic only, so an id
belonging to another clinic is a 400, never a cross-clinic link."""
from django.contrib.auth import get_user_model
from django.utils.text import slugify
from rest_framework import serializers

from appointments.models import PatientRecordAccess
from doctors.models import Department, DoctorProfile, FeeGrade
from doctors.serializers import DepartmentSerializer, FeeGradeSerializer
from hms_project.tenancy import current_clinic
from .models import Clinic

User = get_user_model()


class ClinicScopedSerializerMixin:
    """`self.clinic` is the request's clinic (always set in the views' context)."""

    @property
    def clinic(self):
        return current_clinic(self.context['request'])

    def check_unique_in_clinic(self, model, attrs, *fields):
        """Per-clinic uniqueness as a 400 (the DB constraint is the backstop)."""
        others = model.objects.filter(clinic=self.clinic)
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        for field in fields:
            if field in attrs and others.filter(**{f'{field}__iexact': attrs[field]}).exists():
                raise serializers.ValidationError({field: f'This clinic already has one with this {field}.'})


class ClinicInfoSerializer(serializers.ModelSerializer):
    """Public: enough for the app to brand itself and pick hospital or solo behaviour."""

    class Meta:
        model = Clinic
        fields = ['name', 'slug', 'practice_type', 'status']
        read_only_fields = fields


class ClinicSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        fields = ['name', 'slug', 'practice_type', 'status']
        read_only_fields = ['slug', 'practice_type', 'status']  # set by the provider


class ManageDepartmentSerializer(ClinicScopedSerializerMixin, serializers.ModelSerializer):
    """Full department editing for admins. Model validators (code format, colour
    contrast) run here too, so bad input is a 400, not a 500."""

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

    def validate(self, attrs):
        self.check_unique_in_clinic(Department, attrs, 'name', 'slug', 'code')
        return attrs


class ManageDoctorSerializer(ClinicScopedSerializerMixin, serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    joined = serializers.DateTimeField(source='user.date_joined', read_only=True)
    department = DepartmentSerializer(read_only=True)
    department_id = serializers.PrimaryKeyRelatedField(
        source='department', queryset=Department.objects.none(), write_only=True, required=False, allow_null=True,
    )
    fee_grade = FeeGradeSerializer(read_only=True)
    fee_grade_id = serializers.PrimaryKeyRelatedField(
        source='fee_grade', queryset=FeeGrade.objects.none(), write_only=True, required=False, allow_null=True,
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

    def get_fields(self):
        fields = super().get_fields()
        fields['department_id'].queryset = Department.objects.filter(clinic=self.clinic)
        fields['fee_grade_id'].queryset = FeeGrade.objects.filter(clinic=self.clinic)
        return fields

    def get_suggested_fee_grade(self, doctor):
        if not doctor.has_completed_setup:
            return None  # their experience isn't filled in yet
        grade = FeeGrade.suggest_for(self.clinic, doctor.experience_years)
        return FeeGradeSerializer(grade).data if grade else None

    def get_invite_pending(self, doctor):
        return not doctor.user.has_usable_password()


class InviteDoctorSerializer(ClinicScopedSerializerMixin, serializers.Serializer):
    """POST /api/manage/doctors/invite/: the admin adds a doctor and where they sit."""
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=15, required=False, allow_blank=True)
    department_id = serializers.PrimaryKeyRelatedField(source='department', queryset=Department.objects.none())
    fee_grade_id = serializers.PrimaryKeyRelatedField(source='fee_grade', queryset=FeeGrade.objects.none())
    room = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def get_fields(self):
        fields = super().get_fields()
        fields['department_id'].queryset = Department.objects.filter(clinic=self.clinic, is_active=True)
        fields['fee_grade_id'].queryset = FeeGrade.objects.filter(clinic=self.clinic)
        return fields

    def validate_email(self, value):
        if User.objects.filter(clinic=self.clinic, email__iexact=value).exists():
            raise serializers.ValidationError('Someone with this email already has an account at this clinic.')
        return value.lower()


class ManageFeeGradeSerializer(ClinicScopedSerializerMixin, serializers.ModelSerializer):
    doctor_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = FeeGrade
        fields = ['id', 'name', 'fee', 'min_experience_years', 'display_order', 'doctor_count']

    def validate(self, attrs):
        self.check_unique_in_clinic(FeeGrade, attrs, 'name')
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
