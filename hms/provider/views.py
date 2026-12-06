"""The provider layer: Mediflow's own staff onboard customers (hospitals and solo
doctors) with one-time setup codes. No public "register your clinic" page.

/api/provider/...  provider staff only (no clinic on their account)
/api/setup/...     public, rate-limited: a customer redeems their code
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.permissions import IsProviderStaff
from accounts.serializer import UserSerializer
from clinic.defaults import seed_clinic_defaults
from clinic.models import Clinic
from doctors.models import DoctorProfile
from .serializers import CompleteSetupSerializer, ProviderClinicSerializer, SetupCodeSerializer

User = get_user_model()
INVALID_CODE = 'This setup code is invalid, already used or expired. Ask Mediflow for a new one.'


def setup_link():
    return f'{settings.FRONTEND_URL}/setup'


class ProviderClinicViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                            mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """/api/provider/clinics/ -- customers. Creating one returns its setup code (shown once)."""
    permission_classes = [IsProviderStaff]
    serializer_class = ProviderClinicSerializer
    queryset = Clinic.objects.order_by('-created_at')
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            clinic = serializer.save()
            seed_clinic_defaults(clinic)
            code = clinic.issue_setup_code()
        return Response(
            {**self.get_serializer(clinic).data, 'setup_code': code, 'setup_url': setup_link()},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='new-code')
    def new_code(self, request, pk=None):
        clinic = self.get_object()
        if clinic.status != Clinic.Status.PENDING:
            return Response({'detail': 'This customer has already set up their account.'}, status=status.HTTP_400_BAD_REQUEST)
        code = clinic.issue_setup_code()  # the old code stops working
        return Response({**self.get_serializer(clinic).data, 'setup_code': code, 'setup_url': setup_link()})

    @action(detail=True, methods=['post'])
    def suspend(self, request, pk=None):
        clinic = self.get_object()
        clinic.status = Clinic.Status.SUSPENDED
        clinic.save(update_fields=['status'])
        return Response(self.get_serializer(clinic).data)

    @action(detail=True, methods=['post'])
    def reactivate(self, request, pk=None):
        clinic = self.get_object()
        clinic.status = Clinic.Status.ACTIVE if clinic.activated_at else Clinic.Status.PENDING
        clinic.save(update_fields=['status'])
        return Response(self.get_serializer(clinic).data)


class SetupThrottleMixin:
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'setup'


class CheckSetupCodeView(SetupThrottleMixin, APIView):
    """POST /api/setup/check/ {code} -> which customer this code sets up."""

    def post(self, request):
        serializer = SetupCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        clinic = Clinic.for_setup_code(serializer.validated_data['code'])
        if clinic is None:
            return Response({'detail': INVALID_CODE}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'name': clinic.name, 'slug': clinic.slug, 'practice_type': clinic.practice_type,
                         'contact_email': clinic.contact_email})


class CompleteSetupView(SetupThrottleMixin, APIView):
    """POST /api/setup/complete/ -- redeem the code: create the owner and open the clinic.

    Hospital: the owner is its admin. Solo: the owner is the practice's doctor
    and also administers it (manages_clinic). Returns tokens, so they're logged in.
    """

    def post(self, request):
        serializer = CompleteSetupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            found = Clinic.for_setup_code(data['code'])
            # Lock the row: two people racing with one code can't both become owner.
            clinic = Clinic.objects.select_for_update().filter(pk=found.pk).first() if found else None
            if clinic is None or clinic.status != Clinic.Status.PENDING:
                return Response({'detail': INVALID_CODE}, status=status.HTTP_400_BAD_REQUEST)
            solo = clinic.is_solo
            user = User(
                clinic=clinic, email=data['email'].lower(), username=User.objects.unique_username(data['email']),
                first_name=data['first_name'], last_name=data['last_name'],
                phone_number=data.get('phone_number', ''),
                role=User.Role.DOCTOR if solo else User.Role.ADMIN,
                manages_clinic=solo,
                is_active=True,
                email_verified=True,  # the code they were given is the proof
            )
            user.set_password(data['password'])
            user.save()
            if solo:
                # The owner needs no approval; they finish qualification etc. next.
                DoctorProfile.objects.create(
                    user=user, qualification='Not specified', is_verified=True, verified_at=timezone.now(),
                )
            clinic.status = Clinic.Status.ACTIVE
            clinic.activated_at = timezone.now()
            clinic.setup_code_hash = ''
            clinic.setup_code_expires_at = None
            clinic.save(update_fields=['status', 'activated_at', 'setup_code_hash', 'setup_code_expires_at'])

        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data,
            'clinic': {'name': clinic.name, 'slug': clinic.slug, 'practice_type': clinic.practice_type},
        }, status=status.HTTP_201_CREATED)
