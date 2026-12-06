"""Invite links for doctors the clinic admin adds.

Built on Django's password-reset tokens, so there's no token table:
- the token hashes the user's password, so it stops working the moment the
  doctor sets one (single use), and re-sending an invite resets the unusable
  password, which kills the older link;
- it expires after settings.PASSWORD_RESET_TIMEOUT (3 days by default);
- its own key_salt means a password-reset token can't be used as an invite.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode


class InviteTokenGenerator(PasswordResetTokenGenerator):
    key_salt = 'mediflow.accounts.invites.InviteTokenGenerator'


invite_tokens = InviteTokenGenerator()


def invite_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return f'{settings.FRONTEND_URL}/c/{user.clinic.slug}/accept-invite?uid={uid}&token={invite_tokens.make_token(user)}'


def user_for_invite(uid, token):
    """The invited user if the link is valid and not used yet, else None."""
    try:
        user = get_user_model().objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (TypeError, ValueError, OverflowError, get_user_model().DoesNotExist):
        return None
    if user.has_usable_password() or not invite_tokens.check_token(user, token):
        return None
    return user
