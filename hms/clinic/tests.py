import re
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment, PatientRecordAccess
from clinic.models import ClinicSettings
from doctors.models import Availability, Department, DoctorProfile, FeeGrade

User = get_user_model()


def set_practice(practice_type, name='Sunrise Hospital'):
    ClinicSettings.objects.update_or_create(pk=1, defaults={'practice_type': practice_type, 'name': name})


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

    def test_approval_needs_a_fee_grade_in_a_hospital(self):
        self.doctor.department = self.derm
        self.doctor.save()

        response = self.client.post(f'/api/manage/doctors/{self.doctor.id}/approve/')

        self.assertEqual(response.status_code, 400)
        self.assertIn('fee grade', response.data['detail'])

    def test_assign_department_then_approve_then_revoke(self):
        senior = FeeGrade.objects.get(name='Senior Consultant')
        patch = self.client.patch(f'/api/manage/doctors/{self.doctor.id}/',
                                  {'department_id': self.derm.id, 'room': 'Room 214', 'fee_grade_id': senior.id},
                                  format='json')
        self.assertEqual(patch.status_code, 200)
        self.assertEqual(patch.data['department']['code'], 'DRM')
        self.assertEqual(patch.data['consultation_fee'], '800.00')  # the fee follows the grade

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

    def test_solo_doctor_can_choose_an_active_department_only(self):
        set_practice('solo')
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


class PracticeModeEditingTests(ClinicFixture):
    """Who may set a doctor's department, room and fee depends on the practice type."""

    def test_hospital_doctor_cannot_change_department_room_or_fee(self):
        set_practice('hospital')
        self.doctor.department, self.doctor.room = self.derm, 'Room 214'
        self.doctor.save()
        self.client.force_authenticate(self.doctor_user)
        cardio = Department.objects.get(slug='cardiology')

        response = self.client.patch('/api/doctors/me/profile/', {
            'department_id': cardio.id, 'room': 'Penthouse', 'consultation_fee': '5000', 'bio': 'Skin specialist.',
        }, format='json')

        self.assertEqual(response.status_code, 200)
        self.doctor.refresh_from_db()
        self.assertEqual((self.doctor.department, self.doctor.room, self.doctor.consultation_fee),
                         (self.derm, 'Room 214', 500))
        self.assertEqual(self.doctor.bio, 'Skin specialist.')  # their own details still save

    def test_solo_doctor_sets_their_own_room_and_fee(self):
        set_practice('solo')
        self.client.force_authenticate(self.doctor_user)

        self.client.patch('/api/doctors/me/profile/', {'room': 'Room 2', 'consultation_fee': '650'}, format='json')

        self.doctor.refresh_from_db()
        self.assertEqual((self.doctor.room, self.doctor.consultation_fee), ('Room 2', 650))


class FeeGradeTests(ClinicFixture):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.admin)
        self.consultant = FeeGrade.objects.get(name='Consultant')

    def test_changing_a_grade_fee_reprices_its_doctors(self):
        self.doctor.fee_grade = self.consultant
        self.doctor.save()

        response = self.client.patch(f'/api/manage/fee-grades/{self.consultant.id}/', {'fee': '650'}, format='json')

        self.assertEqual(response.status_code, 200)
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.consultation_fee, 650)

    def test_grade_with_doctors_cannot_be_deleted(self):
        self.doctor.fee_grade = self.consultant
        self.doctor.save()

        response = self.client.delete(f'/api/manage/fee-grades/{self.consultant.id}/')

        self.assertEqual(response.status_code, 409)

    def test_experience_suggests_a_grade(self):
        self.doctor.experience_years = 10
        self.doctor.save()

        row = self.client.get(f'/api/manage/doctors/{self.doctor.id}/').data

        self.assertEqual(row['suggested_fee_grade']['name'], 'Senior Consultant')  # 8+ years


class InviteTests(ClinicFixture):
    def setUp(self):
        super().setUp()
        set_practice('hospital')
        self.client.force_authenticate(self.admin)
        self.grade = FeeGrade.objects.get(name='Consultant')

    def invite(self, email='ravi@example.com'):
        with self.captureOnCommitCallbacks(execute=True):  # the email is queued on commit
            return self.client.post('/api/manage/doctors/invite/', {
                'first_name': 'Ravi', 'last_name': 'Menon', 'email': email,
                'department_id': self.derm.id, 'fee_grade_id': self.grade.id, 'room': 'Room 112',
            }, format='json')

    def link_params(self):
        link = re.search(r'https?://\S+accept-invite\S+', mail.outbox[-1].body).group(0)
        query = parse_qs(urlparse(link).query)
        return {'uid': query['uid'][0], 'token': query['token'][0]}

    def test_invited_doctor_sets_a_password_and_logs_in(self):
        response = self.invite()
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['invite_pending'])
        self.assertEqual(response.data['consultation_fee'], '500.00')
        self.assertIn('Sunrise Hospital', mail.outbox[-1].subject)

        self.client.force_authenticate(None)
        params = self.link_params()
        detail = self.client.get('/api/accounts/invite/', params)
        self.assertEqual((detail.data['first_name'], detail.data['department']['code']), ('Ravi', 'DRM'))

        accept = self.client.post('/api/accounts/invite/accept/', {
            **params, 'password': 'Quiet-River-2026', 'password_confirm': 'Quiet-River-2026',
        }, format='json')
        self.assertEqual(accept.status_code, 200)
        login = self.client.post('/api/accounts/login/', {'email': 'ravi@example.com', 'password': 'Quiet-River-2026'})
        self.assertEqual(login.status_code, 200)
        self.assertFalse(login.data['user']['has_profile'])  # next stop: profile setup

        reused = self.client.post('/api/accounts/invite/accept/', {
            **params, 'password': 'Other-River-2026', 'password_confirm': 'Other-River-2026',
        }, format='json')
        self.assertEqual(reused.status_code, 400)  # single use

    def test_patients_see_an_invited_doctor_only_after_their_profile_is_done(self):
        doctor_id = self.invite().data['id']
        self.client.force_authenticate(None)
        self.assertNotIn(doctor_id, [d['id'] for d in self.client.get('/api/doctors/').data['results']])

        doctor = DoctorProfile.objects.get(id=doctor_id)
        doctor.user.set_password('Quiet-River-2026')
        doctor.user.is_active = True
        doctor.user.save()
        doctor.qualification = 'MBBS, DM (Cardiology)'
        doctor.save()

        self.assertIn(doctor_id, [d['id'] for d in self.client.get('/api/doctors/').data['results']])

    def test_resending_an_invite_kills_the_old_link(self):
        doctor_id = self.invite().data['id']
        old = self.link_params()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f'/api/manage/doctors/{doctor_id}/resend-invite/')
        new = self.link_params()
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get('/api/accounts/invite/', old).status_code, 400)
        self.assertEqual(self.client.get('/api/accounts/invite/', new).status_code, 200)

    def test_cannot_invite_an_existing_email_or_in_a_solo_practice(self):
        self.assertEqual(self.invite(email='d@example.com').status_code, 400)
        set_practice('solo')
        self.assertEqual(self.invite(email='new@example.com').status_code, 400)

    def test_doctors_cannot_sign_themselves_up(self):
        self.client.force_authenticate(None)
        response = self.client.post('/api/accounts/register/', {
            'email': 'self@example.com', 'username': 'self', 'first_name': 'Self', 'last_name': 'Signup',
            'role': 'doctor', 'password': 'Quiet-River-2026', 'password_confirm': 'Quiet-River-2026',
        })

        self.assertEqual(response.status_code, 400)
        self.assertIn('role', response.data)


class SetupTests(ClinicFixture):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.admin)

    def test_clinic_info_ignores_a_stale_token(self):
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer expired.or.garbage')

        self.assertEqual(self.client.get('/api/clinic/').status_code, 200)

    def test_public_clinic_info_before_and_after_setup(self):
        self.assertFalse(self.client.get('/api/clinic/').data['is_set_up'])

        self.client.post('/api/manage/setup/', {'practice_type': 'hospital', 'name': 'Sunrise Hospital'})

        info = self.client.get('/api/clinic/').data
        self.assertEqual((info['name'], info['practice_type'], info['is_set_up']), ('Sunrise Hospital', 'hospital', True))
        again = self.client.post('/api/manage/setup/', {'practice_type': 'solo', 'name': 'Other'})
        self.assertEqual(again.status_code, 409)  # chosen once

    def test_solo_setup_turns_the_admin_into_the_practice_doctor(self):
        self.doctor.delete()  # a solo practice can't already have other doctors

        response = self.client.post('/api/manage/setup/', {
            'practice_type': 'solo', 'name': 'Dr. Iyer Skin Clinic', 'first_name': 'Anita', 'last_name': 'Iyer',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['role'], 'doctor')
        self.assertTrue(response.data['user']['is_clinic_admin'])
        self.assertFalse(response.data['user']['has_profile'])  # next: qualification etc.
        self.assertTrue(self.admin.doctor_profile.is_verified)  # no approval step for the owner

    def test_solo_setup_refused_when_other_doctors_exist(self):
        response = self.client.post('/api/manage/setup/', {
            'practice_type': 'solo', 'name': 'Clinic', 'first_name': 'A', 'last_name': 'B',
        })

        self.assertEqual(response.status_code, 400)
        self.assertFalse(ClinicSettings.load().is_set_up)
