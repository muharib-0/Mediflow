"""Log in by email *within a clinic*.

Emails are unique per clinic, not globally, so the clinic comes from the
request (the X-Clinic header, see hms_project/tenancy.py). Without one, only
provider staff (no clinic) can log in; that's also what Django admin uses.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class ClinicEmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, email=None, **kwargs):
        email = email or username
        if not email or password is None:
            return None
        clinic = getattr(request, 'clinic', None)
        user = get_user_model().objects.filter(email__iexact=email.strip(), clinic=clinic).first()
        if user is None:
            get_user_model()().set_password(password)  # same time spent either way (no user enumeration)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
