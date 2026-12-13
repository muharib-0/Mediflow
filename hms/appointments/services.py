"""
Calls to the serverless email function (email_service/handler.py).

These raise on failure on purpose: they run inside Celery tasks
(appointments/tasks.py), and raising is what makes Celery retry.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def _post_to_email_service(payload):
    if not settings.EMAIL_SERVICE_URL:
        # No email service configured (typical locally): skip instead of
        # retrying a call that can only fail and slowing every booking down.
        logger.info('EMAIL_SERVICE_URL not set; skipping %s email', payload['action'])
        return
    response = requests.post(
        settings.EMAIL_SERVICE_URL,
        json=payload,
        # The Lambda refuses requests without this shared secret, so the
        # public URL can't be used to send email to arbitrary addresses.
        headers={'Authorization': f'Bearer {settings.EMAIL_SERVICE_TOKEN}'},
        timeout=10,
    )
    response.raise_for_status()


def _appointment_fields(appointment):
    return {
        'to_email': appointment.patient.email,
        'patient_name': appointment.patient.get_full_name(),
        'doctor_name': f'Dr. {appointment.doctor.get_full_name()}',
        'appointment_date': appointment.date.strftime('%A, %B %d, %Y'),
        'appointment_time': (
            f"{appointment.start_time.strftime('%I:%M %p')} - {appointment.end_time.strftime('%I:%M %p')}"
        ),
    }


def send_booking_confirmation_email(appointment):
    _post_to_email_service({'action': 'BOOKING_CONFIRMATION', **_appointment_fields(appointment)})


def send_cancellation_email(appointment):
    _post_to_email_service({'action': 'APPOINTMENT_CANCELLED', **_appointment_fields(appointment)})
