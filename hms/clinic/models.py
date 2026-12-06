"""Clinic-wide settings. One row: this Mediflow install serves one hospital or one solo practice.

In the multi-hospital (SaaS) phase this becomes one row per tenant.
"""
from django.db import models


class ClinicSettings(models.Model):
    class PracticeType(models.TextChoices):
        HOSPITAL = 'hospital', 'Hospital or clinic with several doctors'
        SOLO = 'solo', 'Solo practice'

    name = models.CharField(max_length=120, blank=True)
    # Blank until the admin finishes first-run setup.
    practice_type = models.CharField(max_length=10, choices=PracticeType.choices, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_settings'
        verbose_name = verbose_name_plural = 'clinic settings'

    def __str__(self):
        return self.name or 'Mediflow'

    def save(self, *args, **kwargs):
        self.pk = 1  # always the one row
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        settings, _ = cls.objects.get_or_create(pk=1)
        return settings

    @property
    def is_set_up(self):
        return bool(self.practice_type)

    @property
    def is_solo(self):
        """Solo: the one doctor is also the admin and sets their own fee, room and specialty.
        Anything else (including not set up yet) gets the stricter hospital rules."""
        return self.practice_type == self.PracticeType.SOLO
