from datetime import timedelta

from django.test import TestCase
from hms_project.testing import ClinicTestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from unittest import mock

from django.contrib import admin

from appointments.models import Appointment
from .admin import DoctorProfileAdmin
from .models import Availability, DoctorProfile


class DoctorApprovalTests(ClinicTestCase):
    """Self-registered doctors stay invisible and unbookable until staff approve them."""

    def setUp(self):
        user_model = get_user_model()
        self.approved = user_model.objects.create_user(clinic=self.clinic, 
            email='approved@example.com', username='approved', password='x-pass-123', role='doctor',
            first_name='Ana', last_name='Approved',
        )
        self.pending = user_model.objects.create_user(clinic=self.clinic, 
            email='pending@example.com', username='pending', password='x-pass-123', role='doctor',
            first_name='Pete', last_name='Pending',
        )
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat@example.com', username='pat', password='x-pass-123', role='patient',
        )
        self.approved_profile = DoctorProfile.objects.create(user=self.approved, qualification='MBBS', is_verified=True)
        self.pending_profile = DoctorProfile.objects.create(user=self.pending, qualification='MBBS')
        tomorrow = timezone.localdate() + timedelta(days=1)
        self.approved_slot = Availability.objects.create(doctor=self.approved, date=tomorrow, start_time='09:00', end_time='09:30')
        self.pending_slot = Availability.objects.create(doctor=self.pending, date=tomorrow, start_time='09:00', end_time='09:30')
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)

    def test_directory_lists_only_approved_doctors(self):
        response = self.client.get('/api/doctors/')

        ids = [doctor['id'] for doctor in response.data['results']]
        self.assertEqual(ids, [self.approved_profile.id])

    def test_directory_does_not_expose_doctor_emails(self):
        response = self.client.get('/api/doctors/')

        self.assertNotIn('email', response.data['results'][0])

    def test_pending_doctor_profile_is_not_found(self):
        response = self.client.get(f'/api/doctors/{self.pending_profile.id}/')

        self.assertEqual(response.status_code, 404)

    def test_public_slots_exclude_pending_doctors(self):
        response = self.client.get('/api/doctors/availability/')

        slot_ids = [slot['id'] for slot in response.data['results']]
        self.assertIn(self.approved_slot.id, slot_ids)
        self.assertNotIn(self.pending_slot.id, slot_ids)

    def test_pending_doctor_cannot_be_booked_by_slot_id(self):
        self.client.force_authenticate(self.patient)

        response = self.client.post(f'/api/appointments/book/{self.pending_slot.id}/', {}, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Appointment.objects.filter(availability=self.pending_slot).exists())

    def test_doctor_cannot_approve_themselves(self):
        self.client.force_authenticate(self.pending)

        response = self.client.patch('/api/doctors/me/profile/', {'is_verified': True}, format='json')

        self.assertEqual(response.status_code, 200)
        self.pending_profile.refresh_from_db()
        self.assertFalse(self.pending_profile.is_verified)

    def test_admin_action_approves_doctor(self):
        model_admin = DoctorProfileAdmin(DoctorProfile, admin.site)
        with mock.patch.object(model_admin, 'message_user'):
            model_admin.approve_doctors(request=None, queryset=DoctorProfile.objects.filter(pk=self.pending_profile.pk))

        self.pending_profile.refresh_from_db()
        self.assertTrue(self.pending_profile.is_verified)
        self.assertIsNotNone(self.pending_profile.verified_at)


class SlotDeletionTests(ClinicTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc@example.com', username='doc', password='safe-password-123', role='doctor',
        )
        self.other_doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc2@example.com', username='doc2', password='safe-password-123', role='doctor',
        )
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat@example.com', username='pat', password='safe-password-123', role='patient',
        )
        self.slot = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=1),
            start_time='09:00', end_time='09:30',
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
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


class AvailabilityApiTests(ClinicTestCase):
    def setUp(self):
        self.doctor = get_user_model().objects.create_user(clinic=self.clinic, 
            email='doctor@example.com',
            username='doctor@example.com',
            password='safe-password-123',
            role='doctor',
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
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

    def expired_slot(self):
        slot = Availability.objects.create(
            doctor=self.doctor,
            date=self.date + timedelta(days=1),
            start_time='09:00',
            end_time='09:30',
        )
        Availability.objects.filter(pk=slot.pk).update(date=self.date - timedelta(days=1))
        return slot

    def test_listing_hides_expired_slots_without_deleting_anything(self):
        # GET requests must not change data; cleanup is a scheduled task.
        slot = self.expired_slot()

        public = self.client.get('/api/doctors/availability/')
        own = self.client.get('/api/doctors/me/availability/')

        self.assertEqual(public.status_code, 200)
        self.assertNotIn(slot.id, [s['id'] for s in public.data['results']])
        self.assertNotIn(slot.id, [s['id'] for s in own.data['results']])
        self.assertTrue(Availability.objects.filter(pk=slot.pk).exists())

    def test_nightly_cleanup_task_deletes_unused_expired_slots(self):
        from .tasks import cleanup_expired_slots

        slot = self.expired_slot()

        self.assertEqual(cleanup_expired_slots(), 1)
        self.assertFalse(Availability.objects.filter(pk=slot.pk).exists())
