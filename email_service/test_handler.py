"""Run with: python -m unittest discover -s email_service"""
import json
import os
import unittest
from unittest import mock

import handler

TOKEN = 'test-token'
GOOD_BODY = {
    'action': 'BOOKING_CONFIRMATION',
    'to_email': 'patient@example.com',
    'patient_name': 'Asha',
    'doctor_name': 'Dr. Rao',
    'appointment_date': 'Monday, January 05, 2027',
    'appointment_time': '09:00 AM - 09:30 AM',
}


def event(body=GOOD_BODY, token=TOKEN):
    headers = {'Authorization': f'Bearer {token}'} if token else {}
    return {'headers': headers, 'body': json.dumps(body)}


@mock.patch.dict(os.environ, {'EMAIL_SERVICE_TOKEN': TOKEN, 'SMTP_USER': 'u', 'SMTP_PASSWORD': 'p'})
class SendEmailTests(unittest.TestCase):
    def test_request_without_token_is_rejected(self):
        self.assertEqual(handler.send_email(event(token=None), None)['statusCode'], 401)

    def test_request_with_wrong_token_is_rejected(self):
        self.assertEqual(handler.send_email(event(token='guess'), None)['statusCode'], 401)

    def test_unconfigured_token_rejects_everything(self):
        with mock.patch.dict(os.environ, {'EMAIL_SERVICE_TOKEN': ''}):
            self.assertEqual(handler.send_email(event(token=''), None)['statusCode'], 401)

    def test_header_name_is_case_insensitive(self):
        lowercase = {'headers': {'authorization': f'Bearer {TOKEN}'}, 'body': json.dumps(GOOD_BODY)}
        with mock.patch('handler.smtplib.SMTP'):
            self.assertEqual(handler.send_email(lowercase, None)['statusCode'], 200)

    def test_invalid_recipient_is_rejected(self):
        response = handler.send_email(event({**GOOD_BODY, 'to_email': 'not-an-email'}), None)
        self.assertEqual(response['statusCode'], 400)

    def test_unknown_action_is_rejected(self):
        response = handler.send_email(event({**GOOD_BODY, 'action': 'SIGNUP_WELCOME'}), None)
        self.assertEqual(response['statusCode'], 400)

    def test_valid_request_sends_via_smtp(self):
        with mock.patch('handler.smtplib.SMTP') as smtp:
            response = handler.send_email(event(), None)

        self.assertEqual(response['statusCode'], 200)
        smtp.return_value.__enter__.return_value.send_message.assert_called_once()

    def test_smtp_failure_returns_generic_error(self):
        with mock.patch('handler.smtplib.SMTP', side_effect=OSError('connection refused to 10.0.0.5')):
            response = handler.send_email(event(), None)

        self.assertEqual(response['statusCode'], 502)
        self.assertNotIn('10.0.0.5', response['body'])

    def test_missing_smtp_credentials_is_an_error_not_a_fake_success(self):
        with mock.patch.dict(os.environ, {'SMTP_USER': '', 'SMTP_PASSWORD': ''}):
            self.assertEqual(handler.send_email(event(), None)['statusCode'], 502)


class BuildEmailTests(unittest.TestCase):
    def test_user_supplied_values_are_html_escaped(self):
        _, html = handler.build_email('BOOKING_CONFIRMATION', {
            **GOOD_BODY, 'patient_name': '<a href="https://evil.example">Reset password</a>',
        })

        self.assertNotIn('<a href', html)
        self.assertIn('&lt;a href=', html)

    def test_cancellation_template_exists(self):
        subject, _ = handler.build_email('APPOINTMENT_CANCELLED', GOOD_BODY)
        self.assertIn('cancelled', subject.lower())


if __name__ == '__main__':
    unittest.main()
