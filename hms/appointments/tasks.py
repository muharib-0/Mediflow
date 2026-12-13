"""
Background work triggered by bookings and cancellations.

Every task takes an appointment id (not the object), reloads the row, and
is safe to run more than once: Celery may retry it, and a retried task
must not send duplicate calendar events.
"""
import logging

import requests
from celery import shared_task

from calendar_integration.services import GoogleCalendarService
from .models import Appointment
from .services import send_booking_confirmation_email, send_cancellation_email

logger = logging.getLogger(__name__)

EMAIL_RETRY = {
    'autoretry_for': (requests.RequestException,),
    'retry_backoff': True,
    'retry_kwargs': {'max_retries': 5},
}


def _load(appointment_id):
    return (
        Appointment.objects.select_related('patient', 'availability', 'availability__doctor')
        .filter(pk=appointment_id)
        .first()
    )


@shared_task(**EMAIL_RETRY)
def email_booking_confirmation(appointment_id):
    appointment = _load(appointment_id)
    if appointment is None or appointment.status == 'cancelled':
        return
    send_booking_confirmation_email(appointment)


@shared_task(**EMAIL_RETRY)
def email_cancellation(appointment_id):
    appointment = _load(appointment_id)
    if appointment is None:
        return
    send_cancellation_email(appointment)


@shared_task
def add_appointment_to_calendars(appointment_id):
    """Create Google Calendar events for whoever has connected a calendar."""
    appointment = _load(appointment_id)
    if appointment is None or appointment.status == 'cancelled':
        return

    service = GoogleCalendarService()
    changed = []
    # An existing event id means this already ran, so a retry adds nothing.
    if appointment.doctor.has_google_calendar_connected and not appointment.google_event_id_doctor:
        event = service.create_appointment_event(appointment, for_doctor=True)
        if event:
            appointment.google_event_id_doctor = event.get('id', '')
            changed.append('google_event_id_doctor')
    if appointment.patient.has_google_calendar_connected and not appointment.google_event_id_patient:
        event = service.create_appointment_event(appointment, for_doctor=False)
        if event:
            appointment.google_event_id_patient = event.get('id', '')
            changed.append('google_event_id_patient')
    if changed:
        appointment.save(update_fields=[*changed, 'updated_at'])


@shared_task
def remove_appointment_from_calendars(appointment_id):
    """Delete the calendar events created for a cancelled appointment."""
    appointment = _load(appointment_id)
    if appointment is None:
        return

    service = GoogleCalendarService()
    changed = []
    if appointment.google_event_id_doctor and service.delete_event(appointment.doctor, appointment.google_event_id_doctor):
        appointment.google_event_id_doctor = ''
        changed.append('google_event_id_doctor')
    if appointment.google_event_id_patient and service.delete_event(appointment.patient, appointment.google_event_id_patient):
        appointment.google_event_id_patient = ''
        changed.append('google_event_id_patient')
    if changed:
        appointment.save(update_fields=[*changed, 'updated_at'])
