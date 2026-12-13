"""
Models for appointment booking.
"""
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class Appointment(models.Model):
    """Appointment model linking patients to doctor availability slots."""
    
    STATUS_CHOICES = [
        ('confirmed', 'Confirmed'),
        ('checked_in', 'Checked In'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('no_show', 'No Show'),
        ('cancelled', 'Cancelled'),
    ]

    # The doctor-driven lifecycle. Statuses only move forward; completed,
    # no_show and cancelled are final. Cancelling goes through cancel(), not
    # this table, because it also frees the slot.
    ALLOWED_TRANSITIONS = {
        'confirmed': {'checked_in', 'in_progress', 'completed', 'no_show'},
        'checked_in': {'in_progress', 'completed'},
        'in_progress': {'completed'},
        'completed': set(),
        'no_show': set(),
        'cancelled': set(),
    }
    # A prescription needs the patient to have actually turned up.
    PRESCRIBABLE_STATUSES = {'checked_in', 'in_progress', 'completed'}

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='appointments'
    )
    # The slot's clinic (set in save). The patient must belong to the same clinic.
    clinic = models.ForeignKey('clinic.Clinic', on_delete=models.CASCADE, related_name='+')
    # A ForeignKey, not a OneToOneField: a cancelled appointment keeps its row
    # (it's part of the patient's record), and the slot must still be
    # bookable again. "Only one live appointment per slot" is enforced by the
    # partial unique constraint in Meta instead.
    # PROTECT: deleting a slot must never silently delete medical history.
    availability = models.ForeignKey(
        'doctors.Availability',
        on_delete=models.PROTECT,
        related_name='appointments',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='confirmed'
    )
    reason = models.TextField(blank=True, help_text='Reason for appointment')
    notes = models.TextField(blank=True, help_text='Additional notes')
    
    # Google Calendar event IDs
    google_event_id_doctor = models.CharField(max_length=255, blank=True)
    google_event_id_patient = models.CharField(max_length=255, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    cancelled_at = models.DateTimeField(blank=True, null=True)
    
    class Meta:
        db_table = 'appointments'
        verbose_name = 'Appointment'
        verbose_name_plural = 'Appointments'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['availability'],
                condition=~models.Q(status='cancelled'),
                name='unique_active_appointment_per_slot',
            ),
        ]
    
    def __str__(self):
        doctor = self.availability.doctor
        return f"Appointment: {self.patient.get_full_name()} with Dr. {doctor.get_full_name()} on {self.availability.date}"
    
    def save(self, *args, **kwargs):
        if not self.clinic_id and self.availability_id:
            self.clinic_id = self.availability.clinic_id
        # Last line of defence for tenant isolation: never book across clinics.
        if self.patient.clinic_id != self.clinic_id:
            raise ValueError("An appointment must be in the patient's own clinic.")
        super().save(*args, **kwargs)

    @property
    def doctor(self):
        return self.availability.doctor
    
    @property
    def date(self):
        return self.availability.date
    
    @property
    def start_time(self):
        return self.availability.start_time
    
    @property
    def end_time(self):
        return self.availability.end_time

    def transition_error(self, new_status):
        """Why the doctor can't move this appointment to new_status (None if allowed)."""
        if new_status not in self.ALLOWED_TRANSITIONS.get(self.status, set()):
            return f"Cannot change status from '{self.status}' to '{new_status}'."
        slot = self.availability
        if new_status in {'checked_in', 'in_progress'} and slot.date != timezone.localdate():
            return 'Patients can only be checked in on the day of the appointment.'
        if new_status in {'completed', 'no_show'} and slot.is_in_future:
            return 'This appointment has not started yet.'
        return None

    @property
    def can_be_cancelled(self):
        """Only a confirmed appointment that hasn't started can be cancelled."""
        return self.status == 'confirmed' and self.availability.is_in_future

    def cancel(self):
        """Cancel the appointment and free up the slot, atomically.

        The slot row is locked first (same lock the booking code takes), so a
        cancel can't interleave with a booking of the same slot.
        """
        Availability = self._meta.get_field('availability').related_model
        with transaction.atomic():
            slot = Availability.objects.select_for_update().get(pk=self.availability_id)
            self.status = 'cancelled'
            self.cancelled_at = timezone.now()
            self.save(update_fields=['status', 'cancelled_at', 'updated_at'])
            slot.is_booked = False
            slot.save(update_fields=['is_booked', 'updated_at'])
            self.availability = slot


class AppointmentPrescription(models.Model):
    """Prescription created for a completed or in-progress consultation."""

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name='prescription',
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='issued_prescriptions',
    )
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='prescriptions',
    )
    diagnosis = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    medications = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'appointment_prescriptions'
        ordering = ['-created_at']

    def __str__(self):
        return f"Prescription for {self.patient.get_full_name()} on {self.appointment.date}"


class PatientRecordAccess(models.Model):
    """Append-only audit trail: which doctor viewed which patient's medical data, and when.

    Medical systems are expected to answer "who looked at my records?".
    SET_NULL keeps the log row even if a user or appointment is later deleted.
    """

    class Record(models.TextChoices):
        HISTORY = 'history', 'Visit history'
        PROFILE = 'profile', 'Medical profile'

    # Stored directly: the log must stay in its clinic even if the users are deleted.
    clinic = models.ForeignKey('clinic.Clinic', on_delete=models.CASCADE, related_name='+')
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='record_accesses_made',
    )
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='record_accesses_received',
    )
    appointment = models.ForeignKey(Appointment, on_delete=models.SET_NULL, null=True, related_name='+')
    record = models.CharField(max_length=20, choices=Record.choices)
    accessed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'patient_record_accesses'
        ordering = ['-accessed_at']

    def save(self, *args, **kwargs):
        if not self.clinic_id:
            self.clinic_id = (self.doctor or self.patient).clinic_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.doctor} viewed {self.patient} ({self.record}) at {self.accessed_at:%Y-%m-%d %H:%M}'
