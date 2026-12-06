from django.contrib import admin


class ProviderAdminSite(admin.AdminSite):
    """Django admin sees every clinic's data, so only Mediflow's own staff (no clinic) get in.
    A clinic's admin uses the clinic admin portal in the React app instead."""

    site_header = 'Mediflow provider admin'

    def has_permission(self, request):
        return bool(getattr(request.user, 'is_provider_staff', False))
