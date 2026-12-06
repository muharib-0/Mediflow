from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('doctors', views.ManageDoctorViewSet, basename='manage-doctor')
router.register('departments', views.ManageDepartmentViewSet, basename='manage-department')
router.register('fee-grades', views.ManageFeeGradeViewSet, basename='manage-fee-grade')

urlpatterns = [
    path('overview/', views.OverviewView.as_view(), name='manage-overview'),
    path('audit/', views.RecordAccessLogView.as_view(), name='manage-audit'),
    path('settings/', views.SettingsView.as_view(), name='manage-settings'),
    path('setup/', views.SetupView.as_view(), name='manage-setup'),
    path('', include(router.urls)),
]
