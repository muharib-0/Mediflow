from django.contrib.admin.apps import AdminConfig


class ProviderAdminConfig(AdminConfig):
    default_site = 'hms_project.admin_site.ProviderAdminSite'
