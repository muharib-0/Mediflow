from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment, PatientRecordAccess
from doctors.models import Availability, Department, DoctorProfile

User = get_user_model()


class ClinicFixture(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(email='admin@example.com', username='admin', password='x-pass-123')
        self.patient = User.objects.create_user(email='p@example.com', username='p', password='x-pass-123', role='patient',
                                                first_name='Asha', last_name='Khan')
        self.doctor_user = User.objects.create_user(email='d@example.com', username='d', password='x-pass-123', role='doctor',
                                                    first_name='Meera', last_name='Rao')
        # Seeded by the departments migration.
        self.derm = Department.objects.get(slug='dermatology')
        self.doctor = DoctorProfile.objects.create(user=self.doctor_user, qualification='MBBS, MD')
        self.client = APIClient()


class AdminRoleTests(ClinicFixture):
    def test_createsuperuser_accounts_get_the_admin_role(self):
        self.assertEqual(self.admin.role, 'admin')
        self.assertTrue(self.admin.is_clinic_admin)

    def test_patients_and_doctors_cannot_use_the_admin_api(self):
        urls = ['/api/manage/overview/', '/api/manage/doctors/', '/api/manage/departments/', '/api/manage/audit/']
        for user in (self.patient, self.doctor_user):
            self.client.force_authenticate(user)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 403, (user.role, url))
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/manage/overview/').status_code, 401)


class DoctorApprovalTests(ClinicFixture):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.admin)

    def test_pending_filter_lists_unapproved_doctors(self):
        response = self.client.get('/api/manage/doctors/?status=pending')

        self.assertEqual([d['id'] for d in response.data['results']], [self.doctor.id])

    def test_approval_needs_a_department(self):
        response = self.client.post(f'/api/manage/doctors/{self.doctor.id}/approve/')

        self.assertEqual(response.status_code, 400)
        self.doctor.refresh_from_db()
        self.assertFalse(self.doctor.is_verified)

    def test_approval_needs_a_finished_profile(self):
        self.doctor.qualification = 'Not specified'  # placeholder from before the doctor's first save
        self.doctor.department = self.derm
        self.doctor.save()

        response = self.client.post(f'/api/manage/doctors/{self.doctor.id}/approve/')

        self.assertEqual(response.status_code, 400)
        self.assertIn('qualification', response.data['detail'])
        self.doctor.refresh_from_db()
        self.assertFalse(self.doctor.is_verified)

    def test_assign_department_then_approve_then_revoke(self):
        patch = self.client.patch(f'/api/manage/doctors/{self.doctor.id}/',
                                  {'department_id': self.derm.id, 'room': 'Room 214'}, format='json')
        self.assertEqual(patch.status_code, 200)
        self.assertEqual(patch.data['department']['code'], 'DRM')

        approve = self.client.post(f'/api/manage/doctors/{self.doctor.id}/approve/')
        self.assertTrue(approve.data['is_verified'])

        revoke = self.client.post(f'/api/manage/doctors/{self.doctor.id}/revoke/')
        self.assertFalse(revoke.data['is_verified'])

    def test_patch_cannot_approve(self):
        self.client.patch(f'/api/manage/doctors/{self.doctor.id}/', {'is_verified': True}, format='json')

        self.doctor.refresh_from_db()
        self.assertFalse(self.doctor.is_verified)


class DepartmentManagementTests(ClinicFixture):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.admin)

    def create(self, **overrides):
        payload = {'name': 'Radiology', 'code': 'rad', 'color': '#5b3fb0', 'patient_label': 'X-rays & scans',
                   'location': 'Block C · Basement', **overrides}
        return self.client.post('/api/manage/departments/', payload, format='json')

    def test_create_department_normalises_code_and_slug(self):
        response = self.create()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['code'], 'RAD')
        self.assertEqual(response.data['slug'], 'radiology')

    def test_too_light_colour_is_rejected(self):
        response = self.create(color='#ffe082')  # white text would be unreadable on it

        self.assertEqual(response.status_code, 400)
        self.assertIn('color', response.data)

    def test_bad_code_is_rejected(self):
        self.assertEqual(self.create(code='R4D!').status_code, 400)

    def test_department_with_doctors_cannot_be_deleted(self):
        self.doctor.department = self.derm
        self.doctor.save()

        response = self.client.delete(f'/api/manage/departments/{self.derm.id}/')

        self.assertEqual(response.status_code, 409)
        self.assertTrue(Department.objects.filter(pk=self.derm.pk).exists())

    def test_empty_department_can_be_deleted(self):
        new_id = self.create().data['id']

        self.assertEqual(self.client.delete(f'/api/manage/departments/{new_id}/').status_code, 204)

    def test_inactive_departments_are_hidden_from_the_public_list(self):
        self.client.patch(f'/api/manage/departments/{self.derm.id}/', {'is_active': False}, format='json')
        self.client.force_authenticate(None)

        slugs = [d['slug'] for d in self.client.get('/api/departments/').data]

        self.assertNotIn('dermatology', slugs)
        self.assertIn('cardiology', slugs)


class PublicDepartmentTests(ClinicFixture):
    def setUp(self):
        super().setUp()
        self.doctor.department = self.derm
        self.doctor.is_verified = True
        self.doctor.save()

    def test_directory_filters_by_department(self):
        dermatology = self.client.get('/api/doctors/?department=dermatology').data['results']
        cardiology = self.client.get('/api/doctors/?department=cardiology').data['results']

        self.assertEqual([d['id'] for d in dermatology], [self.doctor.id])
        self.assertEqual(cardiology, [])
        self.assertEqual(dermatology[0]['department']['code'], 'DRM')

    def test_patients_can_search_in_plain_words(self):
        # "Skin & hair" is the patient label of Dermatology.
        results = self.client.get('/api/doctors/?search=skin').data['results']

        self.assertEqual([d['id'] for d in results], [self.doctor.id])

    def test_doctor_can_choose_an_active_department_only(self):
        self.client.force_authenticate(self.doctor_user)
        cardio = Department.objects.get(slug='cardiology')

        ok = self.client.patch('/api/doctors/me/profile/', {'department_id': cardio.id}, format='json')
        self.assertEqual(ok.data['department']['slug'], 'cardiology')

        cardio.is_active = False
        cardio.save()
        refused = self.client.patch('/api/doctors/me/profile/', {'department_id': cardio.id}, format='json')
        self.assertEqual(refused.status_code, 400)


class OverviewAndAuditTests(ClinicFixture):
    def test_overview_counts(self):
        self.doctor.department = self.derm
        self.doctor.save()
        slot = Availability.objects.create(doctor=self.doctor_user, date=timezone.localdate() + timedelta(days=1),
                                           start_time='09:00', end_time='09:30')
        Appointment.objects.create(patient=self.patient, availability=slot, status='confirmed')
        self.client.force_authenticate(self.admin)

        data = self.client.get('/api/manage/overview/').data

        self.assertEqual(data['pending_doctors'], 1)
        self.assertEqual(data['patients'], 1)
        self.assertEqual(data['appointments_next_7_days'], 1)
        derm = next(d for d in data['upcoming_by_department'] if d['code'] == 'DRM')
        self.assertEqual(derm['upcoming'], 1)

    def test_audit_log_lists_record_views(self):
        PatientRecordAccess.objects.create(doctor=self.doctor_user, patient=self.patient, record='history')
        self.client.force_authenticate(self.admin)

        entry = self.client.get('/api/manage/audit/').data['results'][0]

        self.assertEqual(entry['doctor_name'], 'Dr. Meera Rao')
        self.assertEqual(entry['patient_name'], 'Asha Khan')
        self.assertEqual(entry['record_label'], 'Visit history')
