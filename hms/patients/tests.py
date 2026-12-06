from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from hms_project.testing import ClinicTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment, AppointmentPrescription
from doctors.models import Availability
from .models import HealthMetric, PatientProfile


class PatientEndpointsTests(ClinicTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat@example.com', username='pat', password='x-pass-123', role='patient',
        )
        self.other_patient = user_model.objects.create_user(clinic=self.clinic, 
            email='pat2@example.com', username='pat2', password='x-pass-123', role='patient',
        )
        self.doctor = user_model.objects.create_user(clinic=self.clinic, 
            email='doc@example.com', username='doc', password='x-pass-123', role='doctor',
            first_name='Meera', last_name='Rao',
        )
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
        self.client.force_authenticate(self.patient)

    def prescribe(self, medications, days_ago=0):
        slot = Availability.objects.create(
            doctor=self.doctor, date=timezone.localdate() + timedelta(days=1),
            start_time=f'{9 + days_ago % 8:02d}:00', end_time=f'{9 + days_ago % 8:02d}:30',
        )
        appointment = Appointment.objects.create(patient=self.patient, availability=slot, status='completed')
        prescription = AppointmentPrescription.objects.create(
            appointment=appointment, doctor=self.doctor, patient=self.patient, medications=medications,
        )
        AppointmentPrescription.objects.filter(pk=prescription.pk).update(
            created_at=timezone.now() - timedelta(days=days_ago),
        )

    def test_doctors_cannot_use_patient_endpoints(self):
        self.client.force_authenticate(self.doctor)

        for url in ('/api/patients/dashboard/', '/api/patients/profile/', '/api/patients/metrics/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.client.post('/api/patients/profile/', {'blood_type': 'O+'}, format='json').status_code, 403)
        self.assertFalse(PatientProfile.objects.filter(user=self.doctor).exists())

    def test_dashboard_shows_medications_from_recent_prescriptions(self):
        self.prescribe([{'name': 'Paracetamol', 'dosage': '500mg', 'frequency': 'Every 8 hours'}], days_ago=2)
        self.prescribe([{'name': 'Old antibiotic', 'dosage': '250mg', 'frequency': 'Daily'}], days_ago=45)

        response = self.client.get('/api/patients/dashboard/')

        names = [med['name'] for med in response.data['active_medications']]
        self.assertEqual(names, ['Paracetamol'])
        self.assertEqual(response.data['active_medications'][0]['prescribed_by'], 'Meera Rao')

    def test_metric_can_be_logged_before_profile_setup(self):
        response = self.client.post('/api/patients/metrics/', {'weight_lbs': '150.5', 'bmi': '22.1'}, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertTrue(PatientProfile.objects.filter(user=self.patient).exists())

    def test_patients_only_see_their_own_metrics(self):
        other_profile = PatientProfile.objects.create(user=self.other_patient)
        HealthMetric.objects.create(patient=other_profile, weight_lbs='170.0', bmi='24.0')

        response = self.client.get('/api/patients/metrics/')

        self.assertEqual(response.data['results'], [])
