"""
URL configuration for hms_project project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from clinic.views import ClinicInfoView
from doctors.api_views import DepartmentListView

urlpatterns = [
    path('admin/', admin.site.urls),
    # JSON API for the React frontend
    path('api/accounts/', include('accounts.urls')),
    path('api/departments/', DepartmentListView.as_view(), name='department-list'),
    path('api/doctors/', include('doctors.urls')),
    path('api/patients/', include('patients.urls')),
    path('api/appointments/', include('appointments.urls')),
    path('api/calendar/', include('calendar_integration.urls')),
    path('api/clinic/', ClinicInfoView.as_view(), name='clinic-info'),
    path('api/manage/', include('clinic.urls')),  # clinic admin portal
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
