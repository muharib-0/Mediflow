"""
API views for accounts: register, JWT login (with user info attached),
and the "who am I" endpoint the React app calls on load / after refresh.
"""
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from hms_project.queue import enqueue_on_commit
from hms_project.tenancy import current_clinic
from .models import EmailVerification
from .invites import user_for_invite
from .serializer import AcceptInviteSerializer, RegisterSerializer, UserSerializer
from .tasks import send_verification_otp_email

User = get_user_model()

OTP_LIFETIME = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_OTP_ATTEMPTS = 5


def issue_otp(user, *, force=False):
    """Create (or replace) the user's OTP and email it once the DB commit succeeds."""
    now = timezone.now()
    verification = EmailVerification.objects.filter(user=user).first()
    if verification and not force and now - verification.last_sent_at < RESEND_COOLDOWN:
        return False

    code = f'{secrets.randbelow(1_000_000):06d}'
    EmailVerification.objects.update_or_create(
        user=user,
        defaults={
            'code_hash': make_password(code),
            'expires_at': now + OTP_LIFETIME,
            'attempts': 0,
            'last_sent_at': now,
        },
    )
    # Queued after commit; a queueing failure is logged and the user can
    # request a new code (see hms_project/queue.py).
    enqueue_on_commit(send_verification_otp_email, user.email, code)
    return True


class RegisterView(generics.CreateAPIView):
    """POST /api/accounts/register/"""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # public: ignore any (stale) token
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'register'
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save()
            issue_otp(user, force=True)
        return Response(
            {'user': UserSerializer(user).data, 'message': 'Verification code sent. Verify your email to activate your account.'},
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailOTPView(APIView):
    """POST /api/accounts/verify-email/ with {email, code}."""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # public: ignore any (stale) token
    # The per-code 5-attempt limit stops guessing one code; this per-IP
    # limit stops cycling through "resend, guess 5 times" in a loop.
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'otp'
    invalid_message = 'This code is invalid or has expired. Request a new code.'

    def post(self, request):
        email = str(request.data.get('email', '')).strip().lower()
        code = str(request.data.get('code', '')).strip()
        if not email or not code:
            return Response({'detail': 'Email and verification code are required.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # Lock the row so parallel guesses can't all pass the attempts check
            # before any of them increments the counter.
            verification = (
                EmailVerification.objects.select_for_update()
                .select_related('user')
                .filter(user__email__iexact=email, user__clinic=current_clinic(request))
                .first()
            )
            if not verification or verification.expires_at <= timezone.now():
                return Response({'detail': self.invalid_message}, status=status.HTTP_400_BAD_REQUEST)
            if verification.attempts >= MAX_OTP_ATTEMPTS:
                return Response({'detail': 'Too many incorrect attempts. Request a new code.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)

            verification.attempts += 1
            verification.save(update_fields=['attempts'])
            if not check_password(code, verification.code_hash):
                return Response({'detail': self.invalid_message}, status=status.HTTP_400_BAD_REQUEST)

            user = verification.user
            user.email_verified = True
            user.is_active = True
            user.save(update_fields=['email_verified', 'is_active'])
            verification.delete()
        return Response({'message': 'Email verified. You can now log in.'})


class ResendEmailOTPView(APIView):
    """POST /api/accounts/resend-verification/ with {email}."""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # public: ignore any (stale) token
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'otp'
    generic_message = 'If verification is needed, a code will be sent shortly.'

    def post(self, request):
        email = str(request.data.get('email', '')).strip().lower()
        user = User.objects.filter(clinic=current_clinic(request), email__iexact=email, email_verified=False).first()
        if not user:
            # Same answer whether or not the account exists (no email enumeration).
            return Response({'message': self.generic_message})
        if not issue_otp(user):
            return Response({'detail': 'Please wait one minute before requesting another code.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        return Response({'message': self.generic_message})


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds role/email claims and echoes the user object in the login response."""

    username_field = 'email'

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = UserSerializer(self.user).data
        return data

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['role'] = user.role
        token['email'] = user.email
        return token


class LoginView(TokenObtainPairView):
    """POST /api/accounts/login/ -> { access, refresh, user }"""
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]  # slows password guessing
    throttle_scope = 'login'


class MeView(APIView):
    """GET /api/accounts/me/ returns the authenticated user."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


INVALID_INVITE = 'This invite link is invalid, already used or expired. Ask your clinic admin for a new one.'


class InviteDetailView(APIView):
    """GET /api/accounts/invite/?uid=&token= -- who the invite is for, so the page can greet them."""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # public: ignore any (stale) token
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'otp'

    def get(self, request):
        from doctors.serializers import DepartmentSerializer

        user = user_for_invite(request.query_params.get('uid', ''), request.query_params.get('token', ''))
        if user is None:
            return Response({'detail': INVALID_INVITE}, status=status.HTTP_400_BAD_REQUEST)
        profile = getattr(user, 'doctor_profile', None)
        return Response({
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'clinic_name': user.clinic.name,
            'clinic_slug': user.clinic.slug,
            'department': DepartmentSerializer(profile.department).data if profile and profile.department else None,
        })


class AcceptInviteView(APIView):
    """POST /api/accounts/invite/accept/ {uid, token, password, password_confirm}.

    Following the emailed link proves the address, so the account is
    activated and marked verified with no separate code.
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # public: ignore any (stale) token
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'otp'

    def post(self, request):
        user = user_for_invite(str(request.data.get('uid', '')), str(request.data.get('token', '')))
        if user is None:
            return Response({'detail': INVALID_INVITE}, status=status.HTTP_400_BAD_REQUEST)
        serializer = AcceptInviteSerializer(data=request.data, context={'user': user})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data['password'])  # also invalidates the link
        user.is_active = True
        user.email_verified = True
        user.save(update_fields=['password', 'is_active', 'email_verified'])
        return Response({'email': user.email, 'message': 'Password set. You can now log in.'})
