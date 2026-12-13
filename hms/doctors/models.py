"""
Models for departments, doctor profiles and availability slots.
"""
from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


def _relative_luminance(hex_color):
    """WCAG relative luminance of a #RRGGBB colour."""
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def validate_code_colour(value):
    """Department codes are drawn as white text on this colour, so it must be dark enough to read.

    WCAG asks for a 4.5:1 contrast ratio for normal text; white has luminance 1.
    """
    contrast = 1.05 / (_relative_luminance(value) + 0.05)
    if contrast < 4.5:
        raise ValidationError(
            'This colour is too light for the white department code on it. Pick a darker shade.'
        )


class Department(models.Model):
    """A clinical department, configured by the clinic's admins (not hard-coded).

    The code and colour work like the coloured lines on a hospital floor: the
    same badge appears in search, on the doctor's card and on the appointment.
    """

    clinic = models.ForeignKey('clinic.Clinic', on_delete=models.CASCADE, related_name='departments')
    name = models.CharField(max_length=80)  # "Dermatology"; unique per clinic (Meta)
    slug = models.SlugField(max_length=80)  # used in URLs and filters
    code = models.CharField(
        max_length=4,
        validators=[RegexValidator(r'^[A-Z]{2,4}$', 'Use 2 to 4 capital letters, e.g. DRM.')],
    )
    color = models.CharField(
        max_length=7,
        validators=[RegexValidator(r'^#[0-9a-fA-F]{6}$', 'Use a hex colour like #1d5fd0.'), validate_code_colour],
    )
    # What patients call it, so they can search in their own words ("Skin & hair").
    patient_label = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=120, blank=True)  # "Block B · Floor 2"
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'departments'
        ordering = ['display_order', 'name']
        constraints = [
            models.UniqueConstraint(fields=['clinic', 'slug'], name='unique_department_slug_per_clinic'),
            models.UniqueConstraint(fields=['clinic', 'name'], name='unique_department_name_per_clinic'),
            models.UniqueConstraint(fields=['clinic', 'code'], name='unique_department_code_per_clinic'),
        ]

    def __str__(self):
        return f'{self.code} · {self.name}'


class FeeGrade(models.Model):
    """A consultation fee band the clinic admin sets, e.g. "Senior Consultant, Rs 800".

    Hospitals price a visit by the doctor's designation, not by a formula, so
    the admin gives each doctor a grade. Years of experience only *suggest*
    one (min_experience_years). Used in hospital mode; a solo doctor sets
    their own fee.
    """

    clinic = models.ForeignKey('clinic.Clinic', on_delete=models.CASCADE, related_name='fee_grades')
    name = models.CharField(max_length=60)  # unique per clinic (Meta)
    fee = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    min_experience_years = models.PositiveSmallIntegerField(
        default=0, help_text='Doctors with at least this many years of experience are suggested this grade.',
    )
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'fee_grades'
        ordering = ['display_order', 'fee', 'name']
        constraints = [
            models.UniqueConstraint(fields=['clinic', 'name'], name='unique_fee_grade_name_per_clinic'),
        ]

    def __str__(self):
        return f'{self.name} ({self.fee})'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # A new grade fee applies to every doctor on the grade from now on.
        # Booked appointments aren't priced in the app, so nothing else changes.
        self.doctors.exclude(consultation_fee=self.fee).update(consultation_fee=self.fee)

    @classmethod
    def suggest_for(cls, clinic, experience_years):
        """The clinic's most senior grade this much experience qualifies for, or None."""
        return (
            cls.objects.filter(clinic=clinic, min_experience_years__lte=experience_years or 0)
            .order_by('-min_experience_years', '-fee').first()
        )


class DoctorProfile(models.Model):
    """Extended profile for doctor users."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='doctor_profile'
    )
    # PROTECT: a department with doctors can't be deleted; admins deactivate it instead.
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, null=True, blank=True, related_name='doctors',
    )
    room = models.CharField(max_length=40, blank=True)  # "Room 214"
    # Hospital mode: the admin picks the grade and the fee follows it (see save()).
    fee_grade = models.ForeignKey(
        FeeGrade, on_delete=models.PROTECT, null=True, blank=True, related_name='doctors',
    )
    qualification = models.CharField(max_length=200)
    experience_years = models.PositiveIntegerField(default=0)
    bio = models.TextField(blank=True)
    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=500.00
    )
    is_available = models.BooleanField(default=True)
    # Anyone can sign up with role=doctor, so a doctor is hidden from patients
    # and can't be booked until a clinic admin checks their credentials and
    # approves them in the admin portal. Doctors can't change this themselves.
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'doctor_profiles'
        verbose_name = 'Doctor Profile'
        verbose_name_plural = 'Doctor Profiles'

    def __str__(self):
        department = self.department.name if self.department_id else 'No department'
        return f"Dr. {self.user.get_full_name()} - {department}"

    def save(self, *args, **kwargs):
        if self.fee_grade_id:
            self.consultation_fee = self.fee_grade.fee
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return f"Dr. {self.user.get_full_name()}"

    @property
    def has_completed_setup(self):
        """False while the profile still holds the placeholder made before the doctor's first save."""
        return bool(self.qualification.strip()) and self.qualification != 'Not specified'

    @property
    def is_bookable(self):
        """Same rule as doctors.api_views.bookable_doctors(): approved, accepting
        patients, active account, finished profile."""
        return self.is_verified and self.is_available and self.user.is_active and self.has_completed_setup


class AvailabilityQuerySet(models.QuerySet):
    """Time filters in the clinic's local time zone (settings.TIME_ZONE)."""

    def not_started(self):
        now = timezone.localtime()
        return self.filter(models.Q(date__gt=now.date()) | models.Q(date=now.date(), start_time__gt=now.time()))

    def not_ended(self):
        now = timezone.localtime()
        return self.filter(models.Q(date__gt=now.date()) | models.Q(date=now.date(), end_time__gt=now.time()))

    def ended(self):
        now = timezone.localtime()
        return self.filter(models.Q(date__lt=now.date()) | models.Q(date=now.date(), end_time__lte=now.time()))


class Availability(models.Model):
    """Time slots when doctors are available for appointments."""

    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='availability_slots'
    )
    # Always the doctor's clinic (set in save); stored so queries can filter by clinic directly.
    clinic = models.ForeignKey('clinic.Clinic', on_delete=models.CASCADE, related_name='+')
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_booked = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = AvailabilityQuerySet.as_manager()

    class Meta:
        db_table = 'availability_slots'
        verbose_name = 'Availability Slot'
        verbose_name_plural = 'Availability Slots'
        ordering = ['date', 'start_time']
        # Prevent duplicate slots for the same doctor
        unique_together = ['doctor', 'date', 'start_time', 'end_time']
    
    def __str__(self):
        return f"{self.doctor.get_full_name()} - {self.date} ({self.start_time} - {self.end_time})"
    
    def clean(self):
        """Validate the availability slot."""
        # End time must be after start time
        if self.start_time >= self.end_time:
            raise ValidationError('End time must be after start time.')
        
        # Date must be in the future (for new slots)
        if not self.pk:  # Only for new slots
            # localdate, not now().date(): between midnight and 05:30 IST the
            # UTC date is still "yesterday", and the clinic runs on local time.
            today = timezone.localdate()
            if self.date < today:
                raise ValidationError('Cannot create slots in the past.')
        
        # Check for overlapping slots (only if doctor is set)
        if self.doctor_id:  # Check if doctor is assigned
            overlapping = Availability.objects.filter(
                doctor=self.doctor_id,
                date=self.date,
            ).exclude(pk=self.pk).filter(
                models.Q(start_time__lt=self.end_time, end_time__gt=self.start_time)
            )
            
            if overlapping.exists():
                raise ValidationError('This slot overlaps with an existing slot.')
    
    def save(self, *args, **kwargs):
        if not self.clinic_id and self.doctor_id:
            self.clinic_id = self.doctor.clinic_id
        self.full_clean()
        super().save(*args, **kwargs)
    
    @classmethod
    def delete_expired_slots(cls, doctor=None):
        """Delete past slots that were never used by any appointment.

        A cancelled appointment leaves its slot with is_booked=False, so
        filtering on is_booked alone still deleted slots that carry history
        (and, with the old CASCADE, the cancelled appointments with them).
        Appointment.availability is now on_delete=PROTECT, so excluding any
        slot that has appointments is required, not just safer.

        Runs nightly from Celery Beat (doctors.tasks.cleanup_expired_slots),
        never from a GET request. Returns the number of slots deleted.
        """
        queryset = cls.objects.ended().filter(is_booked=False, appointments__isnull=True)
        if doctor is not None:
            queryset = queryset.filter(doctor=doctor)
        deleted, _ = queryset.delete()
        return deleted

    @property
    def is_in_future(self):
        """Check if the slot is in the future."""
        now = timezone.localtime()
        slot_datetime = timezone.make_aware(
            datetime.combine(self.date, self.start_time), timezone.get_current_timezone()
        )
        return slot_datetime > now

    @property
    def is_available(self):
        """Check if the slot is available for booking."""
        return not self.is_booked and self.is_in_future
    
    @property
    def duration_minutes(self):
        """Get duration of the slot in minutes."""
        from datetime import datetime
        start = datetime.combine(self.date, self.start_time)
        end = datetime.combine(self.date, self.end_time)
        return int((end - start).total_seconds() / 60)