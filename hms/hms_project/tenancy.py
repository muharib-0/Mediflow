"""How a request finds its clinic (the tenant).

The React app lives at /c/<slug>/... and sends `X-Clinic: <slug>` on every
API call. Rules:

- A logged-in clinic user always works in *their own* clinic. Their token is
  rejected if the header names another clinic, so a token from one clinic
  can't be replayed against another.
- The header alone only picks the clinic for public things: the doctor
  directory, sign-up, login. It never grants access to anything.
- Provider staff (no clinic) use the provider API, which doesn't look at the
  header at all.

Views get the clinic from current_clinic(request), never from request data.
"""
from django.http import JsonResponse
from rest_framework import status
from rest_framework.exceptions import APIException, AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

from clinic.models import Clinic

CLINIC_HEADER = 'HTTP_X_CLINIC'
SUSPENDED_MESSAGE = "This clinic's Mediflow account is suspended. Please contact the clinic."


class ClinicMiddleware:
    """Sets request.clinic from the X-Clinic header (or None)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.clinic = None
        slug = request.META.get(CLINIC_HEADER, '').strip().lower()
        if slug:
            clinic = Clinic.objects.filter(slug=slug).first()
            if clinic is None:
                return JsonResponse({'detail': 'There is no clinic at this address.'}, status=404)
            if clinic.is_suspended:
                return JsonResponse({'detail': SUSPENDED_MESSAGE}, status=403)
            request.clinic = clinic
        return self.get_response(request)


class ClinicJWTAuthentication(JWTAuthentication):
    """JWT login that also pins the request to the user's own clinic."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, _ = result
        if user.clinic_id is None:
            return result  # provider staff
        header_clinic = getattr(request, 'clinic', None)
        if header_clinic is not None and header_clinic.id != user.clinic_id:
            raise AuthenticationFailed('This login belongs to a different clinic.', code='wrong_clinic')
        if user.clinic.is_suspended:
            raise PermissionDenied(SUSPENDED_MESSAGE)
        request.clinic = user.clinic
        return result


class ClinicRequired(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Which clinic? Open Mediflow from your clinic's address (/c/<name>)."
    default_code = 'clinic_required'


def current_clinic(request, required=True):
    """The clinic this request works in: the user's own, else the one in the header."""
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated and user.clinic_id:
        return user.clinic
    clinic = getattr(request, 'clinic', None)
    if clinic is None and required:
        raise ClinicRequired()
    return clinic
