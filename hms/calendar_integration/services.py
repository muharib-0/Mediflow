"""
Google Calendar API integration service.
"""
import datetime as dt
import logging
from datetime import datetime

from django.conf import settings
from django.utils import timezone

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)


def _aware_utc(value):
    """google-auth returns naive datetimes that are in UTC. Saved as-is with
    USE_TZ=True and TIME_ZONE='Asia/Kolkata', Django would read them as local
    time, 5.5 hours off."""
    if value is not None and timezone.is_naive(value):
        return timezone.make_aware(value, dt.timezone.utc)
    return value


class GoogleCalendarService:
    """Service class for Google Calendar API operations."""

    SCOPES = ['https://www.googleapis.com/auth/calendar.events']

    def __init__(self):
        self.client_id = settings.GOOGLE_CLIENT_ID
        self.client_secret = settings.GOOGLE_CLIENT_SECRET
        self.redirect_uri = settings.GOOGLE_REDIRECT_URI

    @property
    def is_configured(self):
        return bool(self.client_id and self.client_secret)

    def _flow(self):
        return Flow.from_client_config(
            {
                'web': {
                    'client_id': self.client_id,
                    'client_secret': self.client_secret,
                    'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
                    'token_uri': 'https://oauth2.googleapis.com/token',
                    'redirect_uris': [self.redirect_uri],
                }
            },
            scopes=self.SCOPES,
            redirect_uri=self.redirect_uri,
            # google-auth-oauthlib adds a PKCE code_verifier by default, but
            # the token exchange happens later with a new Flow that doesn't
            # have it, so Google rejected every exchange ("Missing code
            # verifier"). This is a confidential server-side client (it
            # authenticates with client_secret) and the signed `state` blocks
            # forged callbacks, so PKCE is turned off explicitly.
            autogenerate_code_verifier=False,
        )

    def get_authorization_url(self, state):
        """Get the Google consent-screen URL for the given signed state."""
        authorization_url, _ = self._flow().authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent',
            state=state,
        )
        return authorization_url

    def exchange_code_for_tokens(self, code):
        """Exchange authorization code for access and refresh tokens."""
        flow = self._flow()
        flow.fetch_token(code=code)
        credentials = flow.credentials
        return {
            'access_token': credentials.token,
            'refresh_token': credentials.refresh_token,
            'expiry': _aware_utc(credentials.expiry),
        }

    def get_credentials(self, user):
        """Get valid credentials for a user."""
        if not user.google_refresh_token:
            return None

        credentials = Credentials(
            token=user.google_access_token,
            refresh_token=user.google_refresh_token,
            token_uri='https://oauth2.googleapis.com/token',
            client_id=self.client_id,
            client_secret=self.client_secret,
        )

        if user.google_token_expiry and timezone.now() >= user.google_token_expiry:
            try:
                credentials.refresh(Request())
                user.google_access_token = credentials.token
                user.google_token_expiry = _aware_utc(credentials.expiry)
                user.save(update_fields=['google_access_token', 'google_token_expiry'])
            except Exception:
                logger.exception('Could not refresh Google token for user %s', user.pk)
                return None

        return credentials
    
    def create_appointment_event(self, appointment, for_doctor=True):
        """Create a calendar event for an appointment."""
        if for_doctor:
            user = appointment.doctor
            title = f"Appointment with {appointment.patient.get_full_name()}"
            attendee_email = appointment.patient.email
        else:
            user = appointment.patient
            title = f"Appointment with Dr. {appointment.doctor.get_full_name()}"
            attendee_email = appointment.doctor.email
        
        credentials = self.get_credentials(user)
        if not credentials:
            return None
        
        try:
            service = build('calendar', 'v3', credentials=credentials)
            
            # Create event datetime
            start_datetime = datetime.combine(
                appointment.date,
                appointment.start_time
            )
            end_datetime = datetime.combine(
                appointment.date,
                appointment.end_time
            )
            
            # Make timezone aware
            tz = timezone.get_current_timezone()
            start_datetime = timezone.make_aware(start_datetime, tz)
            end_datetime = timezone.make_aware(end_datetime, tz)
            
            event = {
                'summary': title,
                'description': f"""
Hospital Management System - Appointment

{"Patient" if for_doctor else "Doctor"}: {appointment.patient.get_full_name() if for_doctor else "Dr. " + appointment.doctor.get_full_name()}
Reason: {appointment.reason or 'General Consultation'}

This event was automatically created by HMS.
                """.strip(),
                'start': {
                    'dateTime': start_datetime.isoformat(),
                    'timeZone': str(tz),
                },
                'end': {
                    'dateTime': end_datetime.isoformat(),
                    'timeZone': str(tz),
                },
                'attendees': [
                    {'email': attendee_email},
                ],
                'reminders': {
                    'useDefault': False,
                    'overrides': [
                        {'method': 'email', 'minutes': 24 * 60},  # 1 day before
                        {'method': 'popup', 'minutes': 30},  # 30 minutes before
                    ],
                },
            }
            
            created_event = service.events().insert(
                calendarId='primary',
                body=event,
                sendUpdates='all'
            ).execute()
            
            return created_event
        
        except HttpError as e:
            logger.warning("Google Calendar API error: %s", e)
            return None
        except Exception as e:
            logger.exception("Error creating calendar event")
            return None
    
    def delete_event(self, user, event_id):
        """Delete a calendar event."""
        credentials = self.get_credentials(user)
        if not credentials or not event_id:
            return False
        
        try:
            service = build('calendar', 'v3', credentials=credentials)
            service.events().delete(
                calendarId='primary',
                eventId=event_id,
                sendUpdates='all'
            ).execute()
            return True
        except HttpError as e:
            logger.warning("Error deleting calendar event: %s", e)
            return False
