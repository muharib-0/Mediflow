"""The provider panel and setup codes: how a new customer comes onto Mediflow."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from clinic.models import Clinic
from doctors.models import Department, FeeGrade

User = get_user_model()
OWNER = {'first_name': 'Anita', 'last_name': 'Iyer', 'email': 'anita@example.com',
         'password': 'Quiet-River-2026', 'password_confirm': 'Quiet-River-2026'}


class ProviderTests(TestCase):
    def setUp(self):
        self.ops = User.objects.create_superuser(email='ops@mediflow.test', username='ops', password='x-pass-123')
        self.provider = APIClient()
        self.provider.force_authenticate(self.ops)
        self.public = APIClient()

    def create(self, **overrides):
        data = {'name': 'Sunrise Hospital', 'slug': 'sunrise', 'practice_type': 'hospital',
                'contact_email': 'it@sunrise.test', **overrides}
        return self.provider.post('/api/provider/clinics/', data, format='json')

    def test_new_customer_gets_a_one_time_code_and_starter_data(self):
        response = self.create()

        self.assertEqual(response.status_code, 201)
        self.assertRegex(response.data['setup_code'], r'^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$')
        self.assertTrue(response.data['setup_url'].endswith('/setup'))
        clinic = Clinic.objects.get(slug='sunrise')
        self.assertEqual(clinic.status, 'pending')
        self.assertNotIn(response.data['setup_code'], clinic.setup_code_hash)  # only the hash is stored
        self.assertEqual(Department.objects.filter(clinic=clinic).count(), 12)
        self.assertEqual(FeeGrade.objects.filter(clinic=clinic).count(), 3)
        self.assertNotIn('setup_code', self.provider.get(f'/api/provider/clinics/{clinic.id}/').data)  # shown once

    def test_solo_customers_get_no_fee_grades(self):
        self.create(slug='iyer', name="Dr. Iyer's Clinic", practice_type='solo')

        self.assertFalse(FeeGrade.objects.filter(clinic__slug='iyer').exists())

    def test_address_must_be_free_and_not_reserved(self):
        self.create()
        self.assertEqual(self.create(name='Other').status_code, 400)  # slug taken
        self.assertEqual(self.create(slug='provider').status_code, 400)

    def test_only_provider_staff_can_manage_customers(self):
        self.assertEqual(self.public.get('/api/provider/clinics/').status_code, 401)

    def test_hospital_owner_redeems_the_code_and_becomes_its_admin(self):
        code = self.create().data['setup_code']

        check = self.public.post('/api/setup/check/', {'code': code.lower()})  # case and dashes don't matter
        done = self.public.post('/api/setup/complete/', {**OWNER, 'code': code})
        again = self.public.post('/api/setup/complete/', {**OWNER, 'email': 'x@example.com', 'code': code})

        self.assertEqual((check.status_code, check.data['name']), (200, 'Sunrise Hospital'))
        self.assertEqual(done.status_code, 201, done.data)
        self.assertEqual(done.data['user']['role'], 'admin')
        self.assertTrue(done.data['user']['is_clinic_admin'])
        self.assertEqual(Clinic.objects.get(slug='sunrise').status, 'active')
        self.assertEqual(again.status_code, 400)  # single use
        owner = APIClient(HTTP_X_CLINIC='sunrise')
        owner.credentials(HTTP_AUTHORIZATION=f"Bearer {done.data['access']}")
        self.assertEqual(owner.get('/api/manage/overview/').status_code, 200)

    def test_solo_owner_becomes_the_practice_doctor_without_approval(self):
        code = self.create(slug='iyer', name="Dr. Iyer's Clinic", practice_type='solo').data['setup_code']

        done = self.public.post('/api/setup/complete/', {**OWNER, 'code': code})

        user = User.objects.get(email='anita@example.com')
        self.assertEqual((user.role, user.manages_clinic, user.clinic.slug), ('doctor', True, 'iyer'))
        self.assertTrue(user.doctor_profile.is_verified)
        self.assertFalse(done.data['user']['has_profile'])  # next: qualification etc.

    def test_expired_and_replaced_codes_stop_working(self):
        created = self.create()
        old_code = created.data['setup_code']
        new_code = self.provider.post(f"/api/provider/clinics/{created.data['id']}/new-code/").data['setup_code']

        self.assertEqual(self.public.post('/api/setup/check/', {'code': old_code}).status_code, 400)
        self.assertEqual(self.public.post('/api/setup/check/', {'code': new_code}).status_code, 200)
        Clinic.objects.filter(slug='sunrise').update(setup_code_expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.public.post('/api/setup/check/', {'code': new_code}).status_code, 400)

    def test_suspend_and_reactivate(self):
        clinic_id = self.create().data['id']

        self.provider.post(f'/api/provider/clinics/{clinic_id}/suspend/')
        self.assertEqual(APIClient(HTTP_X_CLINIC='sunrise').get('/api/clinic/').status_code, 403)
        self.provider.post(f'/api/provider/clinics/{clinic_id}/reactivate/')
        self.assertEqual(Clinic.objects.get(id=clinic_id).status, 'pending')  # never set up, so back to pending

    def test_provider_sees_counts_not_medical_data(self):
        self.create()

        row = self.provider.get('/api/provider/clinics/').data['results'][0]

        self.assertEqual(set(row) & {'doctors', 'patients', 'appointments_30_days'}, {'doctors', 'patients', 'appointments_30_days'})
        self.assertFalse(any(key in row for key in ('allergies', 'diagnosis', 'prescriptions', 'records')))
