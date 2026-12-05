"""
API views for accounts: register, JWT login (with user info attached),
and the "who am I" endpoint the React app calls on load / after refresh.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import EmailVerification
from .serializer import RegisterSerializer, UserSerializer
from .tasks import send_verification_otp_email

OTP_LIFETIME = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_OTP_ATTEMPTS = 5


def issue_otp(user, *, force=False):
    now = timezone.now()
    verification = getattr(user, 'email_verification', None)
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
    try:
        send_verification_otp_email.delay(user.email, code)
    except Exception:
        if not settings.DEBUG:
            raise
        send_verification_otp_email(user.email, code)
    return True


class RegisterView(generics.CreateAPIView):
    """POST /api/accounts/register/"""
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        issue_otp(user, force=True)
        return Response(
            {'user': UserSerializer(user).data, 'message': 'Verification code sent. Verify your email to activate your account.'},
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailOTPView(APIView):
    """POST /api/accounts/verify-email/ with {email, code}."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = str(request.data.get('email', '')).strip().lower()
        code = str(request.data.get('code', '')).strip()
        if not email or not code:
            return Response({'detail': 'Email and verification code are required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = UserSerializer.Meta.model.objects.filter(email__iexact=email).first()
        verification = getattr(user, 'email_verification', None) if user else None
        now = timezone.now()
        if not verification or verification.expires_at <= now:
            return Response({'detail': 'This code is invalid or has expired. Request a new code.'}, status=status.HTTP_400_BAD_REQUEST)
        if verification.attempts >= MAX_OTP_ATTEMPTS:
            return Response({'detail': 'Too many incorrect attempts. Request a new code.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        verification.attempts += 1
        verification.save(update_fields=['attempts'])
        if not check_password(code, verification.code_hash):
            return Response({'detail': 'This code is invalid or has expired.'}, status=status.HTTP_400_BAD_REQUEST)

        user.email_verified = True
        user.is_active = True
        user.save(update_fields=['email_verified', 'is_active'])
        verification.delete()
        return Response({'message': 'Email verified. You can now log in.'})


class ResendEmailOTPView(APIView):
    """POST /api/accounts/resend-verification/ with {email}."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = str(request.data.get('email', '')).strip().lower()
        user = UserSerializer.Meta.model.objects.filter(email__iexact=email, email_verified=False).first()
        if not user:
            return Response({'message': 'If verification is needed, a code will be sent shortly.'})
        if not issue_otp(user):
            return Response({'detail': 'Please wait one minute before requesting another code.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        return Response({'message': 'If verification is needed, a code will be sent shortly.'})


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


class MeView(APIView):
    """GET /api/accounts/me/ returns the authenticated user."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)
