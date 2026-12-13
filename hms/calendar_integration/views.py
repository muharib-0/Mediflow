"""API views for Google Calendar integration.

The OAuth flow works with JWT auth (no Django session):

1. POST /api/calendar/connect/   -> {"authorization_url": ...}
   `state` is signed and names the requesting user.
2. Browser goes to Google; Google redirects to the React route
   /calendar/callback?code=...&state=...
3. React POSTs {code, state} to /api/calendar/complete/ with the user's JWT.
   The backend accepts it only if `state` was issued to that same user.

Why the callback goes through React: Google's redirect is a plain browser
navigation, so it carries no JWT. Checking "state user == JWT user" stops
the OAuth CSRF attack where someone sends you their own consent link and
your Google calendar ends up connected to their account.
"""
import logging

from django.core import signing
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import GoogleCalendarService

logger = logging.getLogger(__name__)

STATE_SALT = 'calendar-oauth-state'
STATE_MAX_AGE_SECONDS = 10 * 60


class CalendarStatusView(APIView):
    """GET /api/calendar/status/ -> { "connected": true|false }"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'connected': request.user.has_google_calendar_connected})


class CalendarConnectView(APIView):
    """POST /api/calendar/connect/ -> { "authorization_url": "https://accounts.google.com/..." }"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        service = GoogleCalendarService()
        if not service.is_configured:
            return Response(
                {'detail': 'Google Calendar is not configured on this server.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        state = signing.dumps({'uid': request.user.id}, salt=STATE_SALT)
        return Response({'authorization_url': service.get_authorization_url(state)})


class CalendarCompleteView(APIView):
    """POST /api/calendar/complete/  body: { "code": "...", "state": "..." }"""
    permission_classes = [IsAuthenticated]
    invalid_message = 'This calendar connection link is invalid or has expired. Please try again.'

    def post(self, request):
        code = str(request.data.get('code', ''))
        state = str(request.data.get('state', ''))
        try:
            payload = signing.loads(state, salt=STATE_SALT, max_age=STATE_MAX_AGE_SECONDS)
        except signing.BadSignature:  # also covers SignatureExpired
            return Response({'detail': self.invalid_message}, status=status.HTTP_400_BAD_REQUEST)
        if not code or payload.get('uid') != request.user.id:
            return Response({'detail': self.invalid_message}, status=status.HTTP_400_BAD_REQUEST)

        try:
            tokens = GoogleCalendarService().exchange_code_for_tokens(code)
        except Exception:
            logger.exception('Google token exchange failed for user %s', request.user.pk)
            return Response({'detail': 'Google did not accept the connection. Please try again.'},
                            status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        user.google_access_token = tokens['access_token']
        # Google only returns a refresh token on the first consent; keep the old one otherwise.
        if tokens.get('refresh_token'):
            user.google_refresh_token = tokens['refresh_token']
        user.google_token_expiry = tokens['expiry']
        user.save(update_fields=['google_access_token', 'google_refresh_token', 'google_token_expiry'])
        return Response({'connected': user.has_google_calendar_connected})


class CalendarDisconnectView(APIView):
    """POST /api/calendar/disconnect/"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        user.google_access_token = ''
        user.google_refresh_token = ''
        user.google_token_expiry = None
        user.save(update_fields=['google_access_token', 'google_refresh_token', 'google_token_expiry'])
        return Response({'connected': False})
