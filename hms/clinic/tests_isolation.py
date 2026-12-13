"""Tenant isolation: two clinics share one database, and nothing crosses between them.

Each test is a way clinic A's users could try to reach clinic B's data:
by listing, by guessing ids, by reusing a token, or by pointing a request at
B. Every one must fail.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from appointments.models import Appointment, PatientRecordAccess
from doctors.models import Availability, Department, DoctorProfile, FeeGrade
from hms_project.testing import ClinicTestCase, make_clinic

User = get_user_model()
PASSWORD = 'Quiet-River-2026'


def build_clinic(clinic, prefix):
    """An admin, an approved doctor with a slot, a patient with a booking and a record view."""
    users = {
        role: User.objects.create_user(
            clinic=clinic, email=f'{prefix}-{role}@example.com', username=f'{prefix}-{role}', password=PASSWORD,
            role=role, first_name=prefix.title(), last_name=role.title(), email_verified=True,
        )
        for role in ('admin', 'doctor', 'patient')
    }
    department = Department.objects.get(clinic=clinic, slug='dermatology')
    grade = FeeGrade.objects.filter(clinic=clinic).first()
    profile = DoctorProfile.objects.create(
        user=users['doctor'], qualification='MBBS', department=department, fee_grade=grade,
        is_verified=True, verified_at=timezone.now(),
    )
    tomorrow = timezone.localdate() + timedelta(days=1)
    open_slot = Availability.objects.create(doctor=users['doctor'], date=tomorrow, start_time='09:00', end_time='09:30')
    booked_slot = Availability.objects.create(doctor=users['doctor'], date=tomorrow, start_time='10:00', end_time='10:30',
                                              is_booked=True)
    appointment = Appointment.objects.create(patient=users['patient'], availability=booked_slot, status='confirmed')
    PatientRecordAccess.objects.create(doctor=users['doctor'], patient=users['patient'], appointment=appointment,
                                       record='profile')
    return {**users, 'profile': profile, 'department': department, 'grade': grade,
            'open_slot': open_slot, 'appointment': appointment}


class TenantIsolationTests(ClinicTestCase):
    def setUp(self):
        self.other = make_clinic(slug='fortis', name='Fortis Clinic')
        self.a = build_clinic(self.clinic, 'a')
        self.b = build_clinic(self.other, 'b')

    def as_user(self, user):
        client = APIClient(HTTP_X_CLINIC=user.clinic.slug)
        client.force_authenticate(user)
        return client

    # --- public pages -----------------------------------------------------
    def test_directory_departments_and_slots_only_show_the_clinic_in_the_header(self):
        a_client = APIClient(HTTP_X_CLINIC='sunrise')

        doctors = [d['id'] for d in a_client.get('/api/doctors/').data['results']]
        departments = {d['id'] for d in a_client.get('/api/departments/').data}
        slots = [s['id'] for s in a_client.get('/api/doctors/availability/').data['results']]

        self.assertEqual(doctors, [self.a['profile'].id])
        self.assertIn(self.a['department'].id, departments)
        self.assertNotIn(self.b['department'].id, departments)
        self.assertEqual(slots, [self.a['open_slot'].id])
        self.assertEqual(a_client.get(f"/api/doctors/{self.b['profile'].id}/").status_code, 404)

    # --- patients -----------------------------------------------------------
    def test_patient_cannot_book_another_clinics_slot(self):
        response = self.as_user(self.a['patient']).post(f"/api/appointments/book/{self.b['open_slot'].id}/",
                                                       {'reason': 'x'}, format='json')

        self.assertEqual(response.status_code, 404)
        self.b['open_slot'].refresh_from_db()
        self.assertFalse(self.b['open_slot'].is_booked)

    def test_a_token_only_works_in_its_own_clinic(self):
        login = APIClient(HTTP_X_CLINIC='sunrise').post('/api/accounts/login/',
                                                         {'email': 'a-patient@example.com', 'password': PASSWORD})
        replay = APIClient(HTTP_X_CLINIC='fortis')
        replay.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        self.assertEqual(replay.get('/api/appointments/mine/').status_code, 401)

    def test_same_email_is_two_separate_accounts(self):
        for slug, password in (('sunrise', 'Sunrise-Pass-2026'), ('fortis', 'Fortis-Pass-2026')):
            response = APIClient(HTTP_X_CLINIC=slug).post('/api/accounts/register/', {
                'email': 'ravi@example.com', 'first_name': 'Ravi', 'last_name': 'K',
                'password': password, 'password_confirm': password,
            })
            self.assertEqual(response.status_code, 201, response.data)
        User.objects.filter(email='ravi@example.com').update(is_active=True, email_verified=True)

        ok = APIClient(HTTP_X_CLINIC='fortis').post('/api/accounts/login/', {'email': 'ravi@example.com', 'password': 'Fortis-Pass-2026'})
        wrong = APIClient(HTTP_X_CLINIC='fortis').post('/api/accounts/login/', {'email': 'ravi@example.com', 'password': 'Sunrise-Pass-2026'})
        no_clinic = APIClient().post('/api/accounts/login/', {'email': 'ravi@example.com', 'password': 'Fortis-Pass-2026'})

        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data['user']['clinic_slug'], 'fortis')
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(no_clinic.status_code, 401)  # without a clinic, only provider staff can log in

    # --- clinic admins ------------------------------------------------------
    def test_admin_lists_only_their_own_clinic(self):
        client = self.as_user(self.a['admin'])

        doctors = [d['id'] for d in client.get('/api/manage/doctors/?status=').data['results']]
        departments = {d['id'] for d in client.get('/api/manage/departments/').data}
        grades = {g['id'] for g in client.get('/api/manage/fee-grades/').data}
        audit = client.get('/api/manage/audit/').data['results']
        overview = client.get('/api/manage/overview/').data

        self.assertEqual(doctors, [self.a['profile'].id])
        self.assertNotIn(self.b['department'].id, departments)
        self.assertNotIn(self.b['grade'].id, grades)
        self.assertEqual([row['patient_name'] for row in audit], ['A Patient'])
        self.assertEqual((overview['patients'], overview['appointments_next_7_days']), (1, 1))

    def test_admin_cannot_touch_another_clinics_records_by_id(self):
        client = self.as_user(self.a['admin'])
        b_doctor, b_dept, b_grade = self.b['profile'].id, self.b['department'].id, self.b['grade'].id

        self.assertEqual(client.patch(f'/api/manage/doctors/{b_doctor}/', {'room': 'X'}, format='json').status_code, 404)
        self.assertEqual(client.post(f'/api/manage/doctors/{b_doctor}/revoke/').status_code, 404)
        self.assertEqual(client.patch(f'/api/manage/departments/{b_dept}/', {'name': 'X'}, format='json').status_code, 404)
        self.assertEqual(client.delete(f'/api/manage/departments/{b_dept}/').status_code, 404)
        self.assertEqual(client.patch(f'/api/manage/fee-grades/{b_grade}/', {'fee': '1'}, format='json').status_code, 404)
        self.b['profile'].refresh_from_db()
        self.assertTrue(self.b['profile'].is_verified)

    def test_admin_cannot_link_another_clinics_department_or_grade(self):
        response = self.as_user(self.a['admin']).patch(f"/api/manage/doctors/{self.a['profile'].id}/", {
            'department_id': self.b['department'].id, 'fee_grade_id': self.b['grade'].id,
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('department_id', response.data)

    def test_clinic_admins_cannot_use_the_provider_api(self):
        self.assertEqual(self.as_user(self.a['admin']).get('/api/provider/clinics/').status_code, 403)

    # --- suspension ---------------------------------------------------------
    def test_suspended_clinic_is_closed_to_the_public_and_its_users(self):
        self.other.status = 'suspended'
        self.other.save()
        login_while_active = self.b['patient']

        self.assertEqual(APIClient(HTTP_X_CLINIC='fortis').get('/api/doctors/').status_code, 403)
        self.assertEqual(self.as_user(login_while_active).get('/api/appointments/mine/').status_code, 403)
        self.assertEqual(APIClient(HTTP_X_CLINIC='sunrise').get('/api/doctors/').status_code, 200)  # A unaffected
