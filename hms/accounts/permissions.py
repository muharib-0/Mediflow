"""
Role-based DRF permissions.

These check the user's role. Ownership (which patient or doctor a record
belongs to) is enforced by filtering querysets on request.user in each view.
"""
from rest_framework.permissions import BasePermission


class IsPatient(BasePermission):
    message = 'This action is only available to patients.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_patient)


class IsDoctor(BasePermission):
    message = 'This action is only available to doctors.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_doctor)


class IsClinicAdmin(BasePermission):
    message = 'This area is for clinic administrators.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_clinic_admin)


class IsProviderStaff(BasePermission):
    message = 'This area is for Mediflow staff.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_provider_staff)


class IsAppointmentOwner(BasePermission):
    """Object-level check: the requesting patient owns this appointment,
    or the requesting doctor owns the underlying availability slot."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_patient:
            return obj.patient_id == user.id
        if user.is_doctor:
            return obj.availability.doctor_id == user.id
        return False