"""
AWS Lambda that sends Mediflow's transactional emails over SMTP.

Only the Django backend may call it: every request must carry
`Authorization: Bearer <EMAIL_SERVICE_TOKEN>`. Without that check the public
API Gateway URL would let anyone send email that appears to come from
Mediflow (an open relay).

Request body:
    {"action": "BOOKING_CONFIRMATION" | "APPOINTMENT_CANCELLED",
     "to_email": "...", "patient_name": "...", "doctor_name": "...",
     "appointment_date": "...", "appointment_time": "..."}
"""
import hmac
import json
import logging
import os
import re
import smtplib
from email.mime.text import MIMEText
from html import escape

logger = logging.getLogger()
logger.setLevel(logging.INFO)

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _response(status_code, body):
    return {'statusCode': status_code, 'body': json.dumps(body)}


def _is_authorized(event):
    expected = os.environ.get('EMAIL_SERVICE_TOKEN', '')
    if not expected:
        return False  # fail closed: an unconfigured token must not mean "open"
    headers = {k.lower(): v for k, v in (event.get('headers') or {}).items()}
    supplied = headers.get('authorization', '')
    # compare_digest takes the same time whether or not the strings match,
    # so the token can't be guessed character by character from response times.
    return hmac.compare_digest(supplied, f'Bearer {expected}')


def send_email(event, context):
    if not _is_authorized(event):
        return _response(401, {'error': 'Unauthorized'})

    try:
        body = json.loads(event.get('body') or '{}')
    except json.JSONDecodeError:
        return _response(400, {'error': 'Body must be JSON'})

    to_email = str(body.get('to_email', '')).strip()
    if not EMAIL_RE.match(to_email):
        return _response(400, {'error': 'A valid to_email is required'})

    content = build_email(body.get('action'), body)
    if content is None:
        return _response(400, {'error': 'Unknown action'})
    subject, html = content

    try:
        send_smtp_email(to_email, subject, html)
    except Exception:
        # Log the details for us; never return internals to the caller.
        logger.exception('SMTP send failed')
        return _response(502, {'error': 'Email could not be sent'})
    return _response(200, {'message': 'Email sent'})


def build_email(action, data):
    """Return (subject, html) for a known action, or None.

    Every value from the request is HTML-escaped. Unescaped, a patient name
    like `<a href="https://evil.example">Reset password</a>` would be rendered
    as a real link inside an official-looking Mediflow email.
    """
    patient = escape(str(data.get('patient_name') or 'Patient'))
    doctor = escape(str(data.get('doctor_name') or 'your doctor'))
    date = escape(str(data.get('appointment_date', '')))
    time = escape(str(data.get('appointment_time', '')))
    details = (
        '<div style="background-color:#f8f9fa;padding:15px;border-radius:5px;margin:15px 0;">'
        f'<p><strong>Doctor:</strong> {doctor}</p>'
        f'<p><strong>Date:</strong> {date}</p>'
        f'<p><strong>Time:</strong> {time}</p>'
        '</div>'
    )

    if action == 'BOOKING_CONFIRMATION':
        return 'Appointment confirmed - Mediflow', (
            f'<html><body><h2>Appointment confirmed</h2><p>Dear {patient},</p>'
            f'<p>Your appointment has been booked.</p>{details}'
            '<p>Please arrive 10 minutes early.</p><p>Mediflow</p></body></html>'
        )
    if action == 'APPOINTMENT_CANCELLED':
        return 'Appointment cancelled - Mediflow', (
            f'<html><body><h2>Appointment cancelled</h2><p>Dear {patient},</p>'
            f'<p>This appointment has been cancelled.</p>{details}'
            '<p>You can book a new slot at any time.</p><p>Mediflow</p></body></html>'
        )
    return None


def send_smtp_email(to_email, subject, html):
    """Send via SMTP. Raises on any failure.

    With EMAIL_DRY_RUN=true (local `serverless offline` only) the email is
    logged instead of sent. Missing SMTP settings in any other case are an
    error, not a silent "success".
    """
    if os.environ.get('EMAIL_DRY_RUN', '').lower() == 'true':
        logger.info('Dry run: would send %r to %s', subject, to_email)
        return

    smtp_user = os.environ.get('SMTP_USER')
    smtp_password = os.environ.get('SMTP_PASSWORD')
    if not smtp_user or not smtp_password:
        raise RuntimeError('SMTP_USER / SMTP_PASSWORD are not configured')

    msg = MIMEText(html, 'html')
    msg['From'] = os.environ.get('SMTP_FROM', smtp_user)
    msg['To'] = to_email
    msg['Subject'] = subject

    host = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
    port = int(os.environ.get('SMTP_PORT', '587'))
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(msg)
