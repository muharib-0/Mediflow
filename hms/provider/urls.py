from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('clinics', views.ProviderClinicViewSet, basename='provider-clinic')

provider_urlpatterns = [path('', include(router.urls))]

setup_urlpatterns = [
    path('check/', views.CheckSetupCodeView.as_view(), name='setup-check'),
    path('complete/', views.CompleteSetupView.as_view(), name='setup-complete'),
]
