from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from rest_framework.test import APIClient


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
            '/api/accounts/login/',
            {'email': 'patient@example.com', 'password': 'StrongPass123!'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('user', response.json())
        self.assertEqual(response.json()['user']['email'], self.user.email)
        self.assertEqual(response.json()['user']['role'], self.user.role)


class EmailVerificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_registration_requires_email_otp_before_login(self):
        response = self.client.post('/api/accounts/register/', {
            'email': 'verify@example.com',
            'username': 'verify-user',
            'first_name': 'Verify',
            'last_name': 'User',
            'role': 'patient',
            'phone_number': '',
            'password': 'StrongPass123!',
            'password_confirm': 'StrongPass123!',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(email='verify@example.com')
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)

        login = self.client.post('/api/accounts/login/', {
            'email': 'verify@example.com', 'password': 'StrongPass123!'
        }, format='json')
        self.assertEqual(login.status_code, 401)
