"""The tenant: one row per customer (a hospital or a solo practice) on this Mediflow.

The provider (Mediflow itself) creates a clinic and hands its owner a one-time
setup code; the owner redeems it at /setup to create their account. Every
user, department, fee grade, slot and appointment belongs to one clinic.
"""
import hashlib
import secrets
from datetime import timedelta

from django.db import models
from django.utils import timezone

SETUP_CODE_LIFETIME = timedelta(days=7)
# No 0/O or 1/I, so a code read out over the phone can't be mistyped.
SETUP_CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def hash_setup_code(code):
    """Codes are stored hashed. 60 random bits plus rate limiting make a plain SHA-256 enough,
    and an unsalted hash is what lets us look a clinic up by its code."""
    normalized = ''.join(code.split()).replace('-', '').upper()
    return hashlib.sha256(normalized.encode()).hexdigest()


class Clinic(models.Model):
    class PracticeType(models.TextChoices):
        HOSPITAL = 'hospital', 'Hospital or clinic with several doctors'
        SOLO = 'solo', 'Solo practice'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Waiting for setup'
        ACTIVE = 'active', 'Active'
        SUSPENDED = 'suspended', 'Suspended'

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=50, unique=True)  # the address: /c/<slug>
    practice_type = models.CharField(max_length=10, choices=PracticeType.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    contact_email = models.EmailField(blank=True)  # who the provider sold to
    setup_code_hash = models.CharField(max_length=64, blank=True, db_index=True)
    setup_code_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'clinics'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.slug})'

    @property
    def is_solo(self):
        """Solo: the one doctor is also the admin and sets their own fee, room and specialty."""
        return self.practice_type == self.PracticeType.SOLO

    @property
    def is_suspended(self):
        return self.status == self.Status.SUSPENDED

    def issue_setup_code(self):
        """A new one-time code, e.g. "K7QM-3XRA-PZ9D". Replaces (and so kills) any earlier one.

        Returned once in plain text for the provider to send; only its hash is kept.
        """
        raw = ''.join(secrets.choice(SETUP_CODE_ALPHABET) for _ in range(12))
        code = '-'.join(raw[i:i + 4] for i in (0, 4, 8))
        self.setup_code_hash = hash_setup_code(code)
        self.setup_code_expires_at = timezone.now() + SETUP_CODE_LIFETIME
        self.save(update_fields=['setup_code_hash', 'setup_code_expires_at'])
        return code

    @classmethod
    def for_setup_code(cls, code):
        """The clinic waiting for this code, if the code is valid and unused."""
        if not code or not code.strip():
            return None
        return cls.objects.filter(
            setup_code_hash=hash_setup_code(code),
            status=cls.Status.PENDING,
            setup_code_expires_at__gt=timezone.now(),
        ).first()
