"""
Custom User model for HMS with role-based authentication.
"""
from django.contrib.auth.models import AbstractUser, UserManager
from django.conf import settings
from django.db import models
from django.db.models.functions import Lower
from django.utils.text import slugify


class MediflowUserManager(UserManager):
    def unique_username(self, email):
        """AbstractUser needs a globally unique username, but people log in by email
        (unique per clinic), so nobody types one: derive it from the email."""
        base = slugify(email.split('@')[0])[:140] or 'user'
        candidate, n = base, 1
        while self.filter(username=candidate).exists():
            n += 1
            candidate = f'{base}{n}'
        return candidate

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        # `createsuperuser` makes a provider (Mediflow staff) account: no clinic.
        # Clinic owners come from setup codes, everyone else from their clinic.
        extra_fields.setdefault('role', 'admin')
        extra_fields.setdefault('clinic', None)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Custom User model with role-based authentication."""
    
    class Role(models.TextChoices):
        DOCTOR = 'doctor', 'Doctor'
        PATIENT = 'patient', 'Patient'
        ADMIN = 'admin', 'Admin'
    
    # Accounts are per clinic, like most hospital portals: the same email can
    # have one account at Sunrise Hospital and another at Dr. Iyer's practice.
    # Null clinic = provider staff (Mediflow itself).
    clinic = models.ForeignKey(
        'clinic.Clinic', on_delete=models.PROTECT, null=True, blank=True, related_name='users',
    )
    email = models.EmailField()  # unique per clinic, see Meta.constraints
    # The doctor who owns a solo practice also administers it.
    manages_clinic = models.BooleanField(default=False)
    role = models.CharField(
        max_length=10, 
        choices=Role.choices, 
        default=Role.PATIENT
    )
    phone_number = models.CharField(max_length=15, blank=True)
    email_verified = models.BooleanField(default=False)
    
    # Google Calendar OAuth tokens
    google_access_token = models.TextField(blank=True, null=True)
    google_refresh_token = models.TextField(blank=True, null=True)
    google_token_expiry = models.DateTimeField(blank=True, null=True)
    
    # Profile picture
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    objects = MediflowUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']
    
    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        constraints = [
            models.UniqueConstraint(Lower('email'), 'clinic', name='unique_email_per_clinic'),
            models.UniqueConstraint(
                Lower('email'), condition=models.Q(clinic__isnull=True), name='unique_provider_email',
            ),
        ]
    
    def __str__(self):
        return f"{self.get_full_name() or self.email} ({self.role})"
    
    @property
    def is_doctor(self):
        return self.role == self.Role.DOCTOR
    
    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_clinic_admin(self):
        """A hospital's admin, or the doctor who owns a solo practice."""
        return self.clinic_id is not None and (self.role == self.Role.ADMIN or self.manages_clinic)

    @property
    def is_provider_staff(self):
        """Mediflow's own staff: no clinic. Only they reach the provider panel and Django admin."""
        return self.clinic_id is None and self.is_staff and self.is_active
    
    @property
    def has_google_calendar_connected(self):
        return bool(self.google_refresh_token)


class EmailVerification(models.Model):
    """One short-lived, hashed OTP challenge for a newly registered user."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='email_verification')
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    last_sent_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'email_verifications'
