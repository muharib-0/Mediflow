from datetime import timedelta

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment
from .models import Availability


class SlotDeletionTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(
            email='doc@example.com', username='doc', password='safe-password-123', role='doctor',
        )
        self.other_doctor = user_model.objects.create_user(
            email='doc2@example.com', username='doc2', password='safe-password-123', role='doctor',
        )
        self.patient = user_model.objects.create_user(
            email='pat@example.com', username='pat', password='safe-password-123', role='patient',
        )
        self.slot = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=1),
            start_time='09:00', end_time='09:30',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.doctor)
        self.url = f'/api/doctors/me/availability/{self.slot.id}/'

    def test_free_slot_can_be_deleted(self):
        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Availability.objects.filter(pk=self.slot.pk).exists())

    def test_booked_slot_cannot_be_deleted(self):
        appointment = Appointment.objects.create(patient=self.patient, availability=self.slot, status='confirmed')
        Availability.objects.filter(pk=self.slot.pk).update(is_booked=True)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, 409)
        self.assertTrue(Appointment.objects.filter(pk=appointment.pk).exists())

    def test_slot_with_cancelled_history_cannot_be_deleted(self):
        Appointment.objects.create(patient=self.patient, availability=self.slot, status='cancelled')

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, 409)
        self.assertTrue(Availability.objects.filter(pk=self.slot.pk).exists())

    def test_doctor_cannot_delete_another_doctors_slot(self):
        self.client.force_authenticate(self.other_doctor)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Availability.objects.filter(pk=self.slot.pk).exists())


class AvailabilityApiTests(TestCase):
    def setUp(self):
        self.doctor = get_user_model().objects.create_user(
            email='doctor@example.com',
            username='doctor@example.com',
            password='safe-password-123',
            role='doctor',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.doctor)
        self.date = timezone.localdate()

    def test_overlapping_single_slot_returns_bad_request(self):
        Availability.objects.create(
            doctor=self.doctor,
            date=self.date,
            start_time='09:00',
            end_time='09:30',
        )

        response = self.client.post('/api/doctors/me/availability/', {
            'date': self.date.isoformat(),
            'start_time': '09:15',
            'end_time': '09:45',
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('non_field_errors', response.data)

    def test_expired_slot_is_removed_from_database_when_listing_public_slots(self):
        future_slot = Availability.objects.create(
            doctor=self.doctor,
            date=self.date + timedelta(days=1),
            start_time='09:00',
            end_time='09:30',
        )
        Availability.objects.filter(pk=future_slot.pk).update(date=self.date - timedelta(days=1))

        response = self.client.get('/api/doctors/availability/')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Availability.objects.filter(pk=future_slot.pk).exists())
        self.assertNotIn('09:00', str(response.content))
