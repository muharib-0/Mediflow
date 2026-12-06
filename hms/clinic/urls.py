from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('doctors', views.ManageDoctorViewSet, basename='manage-doctor')
router.register('departments', views.ManageDepartmentViewSet, basename='manage-department')

urlpatterns = [
    path('overview/', views.OverviewView.as_view(), name='manage-overview'),
    path('audit/', views.RecordAccessLogView.as_view(), name='manage-audit'),
    path('', include(router.urls)),
]
