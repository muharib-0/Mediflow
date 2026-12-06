"""Test helpers: every test runs inside a clinic, like every real request does."""
from django.test import TestCase

from clinic.defaults import seed_clinic_defaults
from clinic.models import Clinic


def make_clinic(slug='sunrise', name='Sunrise Hospital', practice_type='hospital', status='active'):
    """An active clinic with the default departments (and fee grades, for a hospital)."""
    clinic = Clinic.objects.create(slug=slug, name=name, practice_type=practice_type, status=status)
    seed_clinic_defaults(clinic)
    return clinic


class ClinicTestCase(TestCase):
    """self.clinic: one active, seeded hospital. Build clients with
    APIClient(HTTP_X_CLINIC=self.clinic.slug) for anonymous requests; a logged-in
    clinic user always works in their own clinic anyway."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.clinic = make_clinic()
