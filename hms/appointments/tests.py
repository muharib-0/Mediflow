from datetime import timedelta
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from hms_project.testing import ClinicTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from doctors.models import Availability, DoctorProfile
from patients.models import PatientProfile
from .models import Appointment, AppointmentPrescription, PatientRecordAccess


@override_settings(EMAIL_SERVICE_URL='https://email.test/email', EMAIL_SERVICE_TOKEN='secret-token')
@mock.patch('appointments.services.requests.post')
class BookingNotificationTests(ClinicTestCase):
    """Emails go out after the booking commits, and an email outage never breaks booking."""

    def setUp(self):
        user_model = get_user_model()
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat@example.com', username='pat', password='x-pass-123', role='patient', first_name='Asha',
        )
        self.doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc@example.com', username='doc', password='x-pass-123', role='doctor',
        )
        DoctorProfile.objects.create(user=self.doctor, qualification='MBBS', is_verified=True)
        self.slot = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=1), start_time='09:00', end_time='09:30',
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
        self.client.force_authenticate(self.patient)

    def book(self):
        # TestCase never commits; run the on_commit callbacks explicitly.
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f'/api/appointments/book/{self.slot.id}/', {'reason': 'Checkup'}, format='json')

    def test_booking_sends_an_authenticated_confirmation_after_commit(self, post):
        response = self.book()

        self.assertEqual(response.status_code, 201)
        post.assert_called_once()
        _, kwargs = post.call_args
        self.assertEqual(kwargs['json']['action'], 'BOOKING_CONFIRMATION')
        self.assertEqual(kwargs['json']['to_email'], 'pat@example.com')
        self.assertEqual(kwargs['headers'], {'Authorization': 'Bearer secret-token'})

    def test_nothing_is_sent_before_commit(self, post):
        # Without running the on_commit callbacks, no email may go out.
        self.client.post(f'/api/appointments/book/{self.slot.id}/', {}, format='json')

        post.assert_not_called()

    def test_email_service_outage_does_not_fail_the_booking(self, post):
        post.side_effect = requests.ConnectionError('email service down')

        response = self.book()

        self.assertEqual(response.status_code, 201)
        self.assertTrue(Appointment.objects.filter(availability=self.slot, status='confirmed').exists())

    def test_cancelling_sends_a_cancellation_email(self, post):
        appointment_id = self.book().data['id']
        post.reset_mock()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f'/api/appointments/{appointment_id}/cancel/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(post.call_args.kwargs['json']['action'], 'APPOINTMENT_CANCELLED')


    def test_no_email_service_configured_skips_the_email(self, post):
        with override_settings(EMAIL_SERVICE_URL=''):
            response = self.book()

        self.assertEqual(response.status_code, 201)
        post.assert_not_called()

class MedicalRecordAccessTests(ClinicTestCase):
    """A doctor sees a patient's medical data only through a live appointment with them."""

    def setUp(self):
        user_model = get_user_model()
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat@example.com', username='pat', password='x-pass-123', role='patient',
        )
        self.doctor_x = user_model.objects.create_user(clinic=self.clinic, 
            email='x@example.com', username='docx', password='x-pass-123', role='doctor',
        )
        self.doctor_y = user_model.objects.create_user(clinic=self.clinic, 
            email='y@example.com', username='docy', password='x-pass-123', role='doctor',
        )
        PatientProfile.objects.create(user=self.patient, allergies=['Penicillin'])
        day = timezone.localdate() + timedelta(days=1)

        def appointment(doctor, start, status, days_ago=0):
            slot = Availability.objects.create(doctor=doctor, date=day, start_time=start, end_time=f'{start[:2]}:30')
            if days_ago:  # save() refuses past dates for new slots, so move it afterwards
                Availability.objects.filter(pk=slot.pk).update(date=timezone.localdate() - timedelta(days=days_ago))
                slot.refresh_from_db()
            return Appointment.objects.create(patient=self.patient, availability=slot, status=status)

        self.x_current = appointment(self.doctor_x, '09:00', 'confirmed')
        self.x_earlier = appointment(self.doctor_x, '10:00', 'completed', days_ago=10)
        self.x_upcoming = appointment(self.doctor_x, '12:00', 'confirmed')  # not history yet
        self.y_visit = appointment(self.doctor_y, '11:00', 'completed', days_ago=5)
        AppointmentPrescription.objects.create(
            appointment=self.y_visit, doctor=self.doctor_y, patient=self.patient, diagnosis="Doctor Y's diagnosis",
        )
        self.y_cancelled = appointment(self.doctor_y, '12:00', 'cancelled')
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)

    def test_history_contains_only_the_doctors_own_earlier_visits(self):
        self.client.force_authenticate(self.doctor_x)

        response = self.client.get(f'/api/appointments/{self.x_current.id}/history/')

        self.assertEqual(response.status_code, 200)
        ids = [visit['appointment_id'] for visit in response.data['history']]
        self.assertEqual(ids, [self.x_earlier.id])
        self.assertNotIn("Doctor Y's diagnosis", str(response.data))

    def test_cancelled_appointment_does_not_unlock_history_or_profile(self):
        self.client.force_authenticate(self.doctor_y)

        history = self.client.get(f'/api/appointments/{self.y_cancelled.id}/history/')
        profile = self.client.get(f'/api/appointments/{self.y_cancelled.id}/patient/')

        self.assertEqual(history.status_code, 404)
        self.assertEqual(profile.status_code, 404)

    def test_doctor_cannot_use_another_doctors_appointment(self):
        self.client.force_authenticate(self.doctor_y)

        response = self.client.get(f'/api/appointments/{self.x_current.id}/patient/')

        self.assertEqual(response.status_code, 404)

    def test_patients_cannot_use_doctor_record_endpoints(self):
        self.client.force_authenticate(self.patient)

        response = self.client.get(f'/api/appointments/{self.x_current.id}/history/')

        self.assertEqual(response.status_code, 403)

    def test_every_view_of_medical_data_is_logged(self):
        self.client.force_authenticate(self.doctor_x)

        self.client.get(f'/api/appointments/{self.x_current.id}/history/')
        self.client.get(f'/api/appointments/{self.x_current.id}/patient/')

        logged = list(PatientRecordAccess.objects.order_by('accessed_at').values_list('doctor', 'patient', 'record'))
        self.assertEqual(logged, [
            (self.doctor_x.id, self.patient.id, 'history'),
            (self.doctor_x.id, self.patient.id, 'profile'),
        ])

    def test_refused_requests_are_not_logged(self):
        self.client.force_authenticate(self.doctor_y)

        self.client.get(f'/api/appointments/{self.y_cancelled.id}/history/')

        self.assertFalse(PatientRecordAccess.objects.exists())


@mock.patch('appointments.services.requests.post')  # no real calls to the email service
class CancelAndRebookTests(ClinicTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='p1@example.com', username='p1', password='safe-password-123', role='patient',
        )
        self.other_patient = user_model.objects.create_user(clinic=self.clinic, 
            email='p2@example.com', username='p2', password='safe-password-123', role='patient',
        )
        self.doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc@example.com', username='doc', password='safe-password-123', role='doctor',
        )
        DoctorProfile.objects.create(user=self.doctor, qualification='MBBS', is_verified=True)
        self.slot = Availability.objects.create(
            doctor=self.doctor,
            date=timezone.localdate() + timedelta(days=1),
            start_time='09:00',
            end_time='09:30',
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)

    def book(self, user):
        self.client.force_authenticate(user)
        return self.client.post(f'/api/appointments/book/{self.slot.id}/', {'reason': 'Checkup'}, format='json')

    def test_cancelled_slot_can_be_booked_again(self, _email):
        first = self.book(self.patient)
        self.assertEqual(first.status_code, 201)

        cancel = self.client.post(f"/api/appointments/{first.data['id']}/cancel/")
        self.assertEqual(cancel.status_code, 200)

        second = self.book(self.other_patient)

        self.assertEqual(second.status_code, 201)
        # The cancelled appointment is kept as history; the new one is live.
        self.assertEqual(
            sorted(Appointment.objects.filter(availability=self.slot).values_list('status', flat=True)),
            ['cancelled', 'confirmed'],
        )
        self.slot.refresh_from_db()
        self.assertTrue(self.slot.is_booked)

    def test_booking_a_taken_slot_returns_409(self, _email):
        self.assertEqual(self.book(self.patient).status_code, 201)

        response = self.book(self.other_patient)

        self.assertEqual(response.status_code, 409)

    def test_database_rejects_two_live_appointments_on_one_slot(self, _email):
        Appointment.objects.create(patient=self.patient, availability=self.slot, status='confirmed')

        with self.assertRaises(IntegrityError), transaction.atomic():
            Appointment.objects.create(patient=self.other_patient, availability=self.slot, status='confirmed')

    def test_expired_slot_cleanup_keeps_slots_that_have_history(self, _email):
        cancelled = Appointment.objects.create(patient=self.patient, availability=self.slot, status='cancelled')
        unused_slot = Availability.objects.create(
            doctor=self.doctor,
            date=timezone.localdate() + timedelta(days=1),
            start_time='10:00',
            end_time='10:30',
        )
        # Move both slots into the past (save() refuses past dates for new slots).
        Availability.objects.filter(pk__in=[self.slot.pk, unused_slot.pk]).update(
            date=timezone.localdate() - timedelta(days=2),
        )

        Availability.delete_expired_slots()

        self.assertTrue(Appointment.objects.filter(pk=cancelled.pk).exists())
        self.assertTrue(Availability.objects.filter(pk=self.slot.pk).exists())
        self.assertFalse(Availability.objects.filter(pk=unused_slot.pk).exists())


class BookingApiTests(ClinicTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='patient@example.com', username='patient@example.com',
            password='safe-password-123', role='patient',
        )
        self.doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doctor@example.com', username='doctor@example.com',
            password='safe-password-123', role='doctor',
        )
        DoctorProfile.objects.create(user=self.doctor, qualification='MBBS', is_verified=True)
        self.slot = Availability.objects.create(
            doctor=self.doctor,
            date=timezone.localdate() + timedelta(days=1),
            start_time='09:00',
            end_time='09:30',
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
        self.client.force_authenticate(self.patient)

    def test_patient_can_book_an_open_slot(self):
        response = self.client.post(
            f'/api/appointments/book/{self.slot.id}/',
            {'reason': 'Routine consultation'}, format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(Appointment.objects.filter(patient=self.patient, availability=self.slot).exists())
        self.slot.refresh_from_db()
        self.assertTrue(self.slot.is_booked)

    def test_doctor_can_update_appointment_to_checked_in_and_in_progress(self):
        # Check-in is only allowed on the day of the appointment.
        Availability.objects.filter(pk=self.slot.pk).update(date=timezone.localdate())
        appointment = Appointment.objects.create(
            patient=self.patient,
            availability=self.slot,
            reason='Routine consultation',
            status='confirmed',
        )
        self.client.force_authenticate(self.doctor)

        checked_in_response = self.client.post(
            f'/api/appointments/{appointment.id}/status/',
            {'status': 'checked_in'},
            format='json',
        )
        self.assertEqual(checked_in_response.status_code, 200)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, 'checked_in')

        in_progress_response = self.client.post(
            f'/api/appointments/{appointment.id}/status/',
            {'status': 'in_progress', 'notes': 'Patient arrived and consultation started.'},
            format='json',
        )
        self.assertEqual(in_progress_response.status_code, 200)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, 'in_progress')
        self.assertIn('consultation started', appointment.notes.lower())

    def test_doctor_can_create_prescription_for_appointment(self):
        appointment = Appointment.objects.create(
            patient=self.patient,
            availability=self.slot,
            reason='Routine consultation',
            status='in_progress',  # prescriptions need the patient to have checked in
        )
        self.client.force_authenticate(self.doctor)

        response = self.client.post(
            f'/api/appointments/{appointment.id}/prescription/',
            {
                'diagnosis': 'Seasonal flu',
                'notes': 'Encourage hydration and rest.',
                'medications': [
                    {
                        'name': 'Paracetamol',
                        'dosage': '500mg',
                        'frequency': 'Every 8 hours',
                        'duration': '3 days',
                        'instructions': 'Take after food.',
                    }
                ],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['id'])

    def test_doctor_can_view_patient_history_for_a_patient(self):
        previous_slot = Availability.objects.create(
            doctor=self.doctor,
            date=timezone.localdate() + timedelta(days=3),
            start_time='10:00',
            end_time='10:30',
        )
        Availability.objects.filter(pk=previous_slot.pk).update(date=timezone.localdate() - timedelta(days=3))
        previous_appointment = Appointment.objects.create(
            patient=self.patient,
            availability=previous_slot,
            reason='Follow-up consultation',
            status='completed',
        )

        self.client.force_authenticate(self.doctor)

        current_appointment = Appointment.objects.create(
            patient=self.patient,
            availability=self.slot,
            reason='Routine consultation',
            status='confirmed',
        )

        response = self.client.get(f'/api/appointments/{current_appointment.id}/history/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['patient_name'], self.patient.get_full_name())
        self.assertEqual(len(response.data['history']), 1)
        self.assertEqual(response.data['history'][0]['appointment_id'], previous_appointment.id)
        self.assertEqual(response.data['history'][0]['reason'], 'Follow-up consultation')

    def test_doctor_patient_history_supports_database_filters(self):
        second_patient = get_user_model().objects.create_user(clinic=self.clinic, 
            email='second-patient@example.com', username='second-patient@example.com',
            password='safe-password-123', role='patient', first_name='Asha', last_name='Khan',
        )
        second_slot = Availability.objects.create(
            doctor=self.doctor,
            date=timezone.localdate() + timedelta(days=2),
            start_time='11:00',
            end_time='11:30',
        )
        Appointment.objects.create(
            patient=second_patient,
            availability=second_slot,
            reason='Headache consultation',
            status='completed',
        )

        self.client.force_authenticate(self.doctor)

        response = self.client.get('/api/appointments/patient-history/?patient=Asha&status=completed')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['patient_name'], 'Asha Khan')
        self.assertEqual(response.data['results'][0]['reason'], 'Headache consultation')


class AppointmentLifecycleTests(ClinicTestCase):
    """Statuses only move forward, at sensible times; prescriptions are validated."""

    def setUp(self):
        user_model = get_user_model()
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat@example.com', username='pat', password='x-pass-123', role='patient',
        )
        self.doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc@example.com', username='doc', password='x-pass-123', role='doctor',
        )
        self.other_doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc2@example.com', username='doc2', password='x-pass-123', role='doctor',
        )
        self.slot = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=7), start_time='09:00', end_time='09:30',
            is_booked=True,
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
        self.client.force_authenticate(self.doctor)

    def appointment(self, status='confirmed'):
        return Appointment.objects.create(patient=self.patient, availability=self.slot, status=status)

    def set_status(self, appointment, new_status):
        return self.client.post(f'/api/appointments/{appointment.id}/status/', {'status': new_status}, format='json')

    def move_slot_to_past(self):
        Availability.objects.filter(pk=self.slot.pk).update(date=timezone.localdate() - timedelta(days=1))

    def test_completed_appointment_cannot_go_back(self):
        self.move_slot_to_past()
        appointment = self.appointment('completed')

        self.assertEqual(self.set_status(appointment, 'in_progress').status_code, 400)
        self.assertEqual(self.set_status(appointment, 'confirmed').status_code, 400)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, 'completed')

    def test_patient_cannot_be_checked_in_days_early(self):
        response = self.set_status(self.appointment(), 'checked_in')

        self.assertEqual(response.status_code, 400)

    def test_no_show_only_after_the_start_time(self):
        appointment = self.appointment()
        self.assertEqual(self.set_status(appointment, 'no_show').status_code, 400)

        self.move_slot_to_past()
        self.assertEqual(self.set_status(appointment, 'no_show').status_code, 200)

    def test_doctor_can_cancel_and_the_slot_is_freed(self):
        appointment = self.appointment()

        response = self.client.post(f'/api/appointments/{appointment.id}/cancel/')

        self.assertEqual(response.status_code, 200)
        self.slot.refresh_from_db()
        self.assertFalse(self.slot.is_booked)

    def test_other_doctor_cannot_cancel(self):
        appointment = self.appointment()
        self.client.force_authenticate(self.other_doctor)

        response = self.client.post(f'/api/appointments/{appointment.id}/cancel/')

        self.assertEqual(response.status_code, 404)

    def test_patient_cannot_cancel_a_visit_in_progress(self):
        appointment = self.appointment('in_progress')
        self.client.force_authenticate(self.patient)

        response = self.client.post(f'/api/appointments/{appointment.id}/cancel/')

        self.assertEqual(response.status_code, 400)

    def prescribe(self, appointment, payload):
        return self.client.post(f'/api/appointments/{appointment.id}/prescription/', payload, format='json')

    def test_prescription_needs_a_checked_in_patient(self):
        response = self.prescribe(self.appointment('confirmed'), {'diagnosis': 'Flu'})

        self.assertEqual(response.status_code, 400)

    def test_malformed_medications_are_rejected_not_stored(self):
        appointment = self.appointment('in_progress')

        response = self.prescribe(appointment, {'medications': [{'name': 'Paracetamol'}]})  # no dosage/frequency

        self.assertEqual(response.status_code, 400)
        self.assertFalse(AppointmentPrescription.objects.exists())
        # The patient's appointment list still works.
        self.client.force_authenticate(self.patient)
        self.assertEqual(self.client.get('/api/appointments/mine/').status_code, 200)

    def test_non_text_diagnosis_is_a_400_not_a_500(self):
        response = self.prescribe(self.appointment('in_progress'), {'diagnosis': {'not': 'text'}})

        self.assertEqual(response.status_code, 400)

    def test_second_prescription_is_a_409(self):
        appointment = self.appointment('in_progress')
        self.assertEqual(self.prescribe(appointment, {'diagnosis': 'Flu'}).status_code, 201)

        self.assertEqual(self.prescribe(appointment, {'diagnosis': 'Flu again'}).status_code, 409)

    def test_doctor_can_correct_a_prescription(self):
        appointment = self.appointment('in_progress')
        self.prescribe(appointment, {'diagnosis': 'Flu', 'medications': [
            {'name': 'Paracetamol', 'dosage': '5000mg', 'frequency': 'Every 8 hours'},
        ]})

        response = self.client.put(f'/api/appointments/{appointment.id}/prescription/', {
            'diagnosis': 'Flu', 'medications': [{'name': 'Paracetamol', 'dosage': '500mg', 'frequency': 'Every 8 hours'}],
        }, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AppointmentPrescription.objects.get().medications[0]['dosage'], '500mg')

    def test_updating_a_missing_prescription_is_404(self):
        response = self.client.put(
            f'/api/appointments/{self.appointment("in_progress").id}/prescription/', {'diagnosis': 'Flu'}, format='json',
        )

        self.assertEqual(response.status_code, 404)

    def test_other_doctor_cannot_update_a_prescription(self):
        appointment = self.appointment('in_progress')
        self.prescribe(appointment, {'diagnosis': 'Flu'})
        self.client.force_authenticate(self.other_doctor)

        response = self.client.put(f'/api/appointments/{appointment.id}/prescription/', {'diagnosis': 'Changed'}, format='json')

        self.assertEqual(response.status_code, 404)
        self.assertEqual(AppointmentPrescription.objects.get().diagnosis, 'Flu')

    def test_my_appointments_are_in_time_order(self):
        later = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=9), start_time='09:00', end_time='09:30',
        )
        earlier = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=8), start_time='09:00', end_time='09:30',
        )
        Appointment.objects.create(patient=self.patient, availability=later)    # booked first
        Appointment.objects.create(patient=self.patient, availability=earlier)  # booked second
        self.client.force_authenticate(self.patient)

        dates = [a['date'] for a in self.client.get('/api/appointments/mine/').data['results']]

        self.assertEqual(dates, sorted(dates))

