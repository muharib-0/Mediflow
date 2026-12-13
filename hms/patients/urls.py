from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import HealthMetricViewSet, PatientDashboardView, PatientProfileViewSet

router = DefaultRouter()
router.register(r'profile', PatientProfileViewSet, basename='patient-profile')
router.register(r'metrics', HealthMetricViewSet, basename='health-metrics')

urlpatterns = [
    path('dashboard/', PatientDashboardView.as_view(), name='patient-dashboard'),
    path('', include(router.urls)),
]
