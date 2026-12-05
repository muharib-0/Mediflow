import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from rest_framework.test import APIClient

from .models import EmailVerification

REGISTER_URL = '/api/accounts/register/'
VERIFY_URL = '/api/accounts/verify-email/'
RESEND_URL = '/api/accounts/resend-verification/'
LOGIN_URL = '/api/accounts/login/'


class LoginPayloadTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email='patient@example.com',
            username='patient1',
            password='StrongPass123!',
            role='patient',
            first_name='Patient',
            last_name='Example',
        )

    def test_login_returns_user_payload_for_frontend(self):
        response = self.client.post(
            LOGIN_URL,
            {'email': 'patient@example.com', 'password': 'StrongPass123!'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('user', response.json())
        self.assertEqual(response.json()['user']['email'], self.user.email)
        self.assertEqual(response.json()['user']['role'], self.user.role)


class HasProfileConsistencyTests(TestCase):
    """Login and /me/ must agree on whether a doctor has finished setup."""

    def test_placeholder_doctor_profile_is_not_a_finished_profile(self):
        from doctors.models import DoctorProfile

        doctor = get_user_model().objects.create_user(
            email='doc@example.com', username='doc', password='StrongPass123!', role='doctor',
        )
        # Opening the setup page creates this placeholder before the form is saved.
        DoctorProfile.objects.create(user=doctor, qualification='Not specified')
        client = APIClient()

        login = client.post(LOGIN_URL, {'email': 'doc@example.com', 'password': 'StrongPass123!'}, format='json')
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        me = client.get('/api/accounts/me/')

        self.assertFalse(login.data['user']['has_profile'])
        self.assertFalse(me.data['has_profile'])


class EmailVerificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def register(self, email='verify@example.com'):
        # The OTP email is queued with transaction.on_commit; TestCase never
        # commits, so run the captured callbacks explicitly.
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(REGISTER_URL, {
                'email': email,
                'username': email.split('@')[0],
                'first_name': 'Verify',
                'last_name': 'User',
                'role': 'patient',
                'phone_number': '',
                'password': 'StrongPass123!',
                'password_confirm': 'StrongPass123!',
            }, format='json')

    def code_from_last_email(self):
        return re.search(r'\b(\d{6})\b', mail.outbox[-1].body).group(1)

    def test_registration_requires_email_otp_before_login(self):
        response = self.register()

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(email='verify@example.com')
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)

        login = self.client.post(LOGIN_URL, {
            'email': 'verify@example.com', 'password': 'StrongPass123!'
        }, format='json')
        self.assertEqual(login.status_code, 401)

    def test_correct_code_activates_account_and_allows_login(self):
        self.register()
        code = self.code_from_last_email()

        response = self.client.post(VERIFY_URL, {'email': 'verify@example.com', 'code': code}, format='json')

        self.assertEqual(response.status_code, 200)
        user = get_user_model().objects.get(email='verify@example.com')
        self.assertTrue(user.is_active)
        self.assertTrue(user.email_verified)
        self.assertFalse(EmailVerification.objects.filter(user=user).exists())
        login = self.client.post(LOGIN_URL, {
            'email': 'verify@example.com', 'password': 'StrongPass123!'
        }, format='json')
        self.assertEqual(login.status_code, 200)

    def test_wrong_codes_are_limited_to_five_attempts(self):
        self.register()
        real_code = self.code_from_last_email()
        wrong_code = '000000' if real_code != '000000' else '111111'

        for _ in range(5):
            response = self.client.post(VERIFY_URL, {'email': 'verify@example.com', 'code': wrong_code}, format='json')
            self.assertEqual(response.status_code, 400)

        # Even the right code is refused once the attempts are used up.
        response = self.client.post(VERIFY_URL, {'email': 'verify@example.com', 'code': real_code}, format='json')
        self.assertEqual(response.status_code, 429)
        self.assertFalse(get_user_model().objects.get(email='verify@example.com').is_active)

    def test_resend_has_a_cooldown(self):
        self.register()

        response = self.client.post(RESEND_URL, {'email': 'verify@example.com'}, format='json')

        self.assertEqual(response.status_code, 429)
        self.assertEqual(len(mail.outbox), 1)

    def test_resend_does_not_reveal_whether_an_account_exists(self):
        response = self.client.post(RESEND_URL, {'email': 'nobody@example.com'}, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
