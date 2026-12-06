import datetime as dt
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import TestCase, override_settings
from hms_project.testing import ClinicTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .services import _aware_utc
from .views import STATE_SALT

GOOGLE = {'GOOGLE_CLIENT_ID': 'client-id', 'GOOGLE_CLIENT_SECRET': 'client-secret'}


@override_settings(**GOOGLE)
class CalendarOAuthTests(ClinicTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(clinic=self.clinic, email='u@example.com', username='u', password='x-pass-123')
        self.attacker = user_model.objects.create_user(clinic=self.clinic, email='a@example.com', username='a', password='x-pass-123')
        self.client = APIClient(HTTP_X_CLINIC=self.clinic.slug)
        self.client.force_authenticate(self.user)

    def connect_url_state(self, user):
        self.client.force_authenticate(user)
        url = self.client.post('/api/calendar/connect/').data['authorization_url']
        return parse_qs(urlparse(url).query)

    def test_connect_returns_google_consent_url_with_signed_state(self):
        query = self.connect_url_state(self.user)

        self.assertEqual(signing.loads(query['state'][0], salt=STATE_SALT), {'uid': self.user.id})
        self.assertEqual(query['access_type'], ['offline'])
        # PKCE is off on purpose; a code_challenge here would break the exchange.
        self.assertNotIn('code_challenge', query)

    @override_settings(GOOGLE_CLIENT_ID='', GOOGLE_CLIENT_SECRET='')
    def test_connect_without_google_config_is_503(self):
        self.assertEqual(self.client.post('/api/calendar/connect/').status_code, 503)

    @mock.patch('calendar_integration.views.GoogleCalendarService.exchange_code_for_tokens')
    def test_complete_saves_tokens_for_the_user_who_started_the_flow(self, exchange):
        exchange.return_value = {
            'access_token': 'access', 'refresh_token': 'refresh',
            'expiry': timezone.now() + dt.timedelta(hours=1),
        }
        state = self.connect_url_state(self.user)['state'][0]

        response = self.client.post('/api/calendar/complete/', {'code': 'abc', 'state': state}, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'connected': True})
        self.user.refresh_from_db()
        self.assertEqual(self.user.google_refresh_token, 'refresh')

    @mock.patch('calendar_integration.views.GoogleCalendarService.exchange_code_for_tokens')
    def test_someone_elses_state_is_rejected(self, exchange):
        # The attacker starts a flow and tricks the victim into completing it.
        attackers_state = self.connect_url_state(self.attacker)['state'][0]
        self.client.force_authenticate(self.user)

        response = self.client.post('/api/calendar/complete/', {'code': 'abc', 'state': attackers_state}, format='json')

        self.assertEqual(response.status_code, 400)
        exchange.assert_not_called()

    @mock.patch('calendar_integration.views.GoogleCalendarService.exchange_code_for_tokens')
    def test_forged_state_is_rejected(self, exchange):
        response = self.client.post(
            '/api/calendar/complete/', {'code': 'abc', 'state': f'{{"uid": {self.user.id}}}'}, format='json',
        )

        self.assertEqual(response.status_code, 400)
        exchange.assert_not_called()

    def test_disconnect_clears_tokens(self):
        self.user.google_refresh_token = 'refresh'
        self.user.save()

        response = self.client.post('/api/calendar/disconnect/')

        self.assertEqual(response.data, {'connected': False})
        self.user.refresh_from_db()
        self.assertFalse(self.user.has_google_calendar_connected)


class TokenExpiryTests(ClinicTestCase):
    def test_naive_google_expiry_is_treated_as_utc(self):
        naive_utc = dt.datetime(2027, 1, 5, 10, 0, 0)

        aware = _aware_utc(naive_utc)

        self.assertEqual(aware, dt.datetime(2027, 1, 5, 10, 0, 0, tzinfo=dt.timezone.utc))
