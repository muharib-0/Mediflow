from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='register'),
    path('verify-email/', views.VerifyEmailOTPView.as_view(), name='verify-email'),
    path('resend-verification/', views.ResendEmailOTPView.as_view(), name='resend-verification'),
    path('login/', views.LoginView.as_view(), name='login'),
    path('login/refresh/', TokenRefreshView.as_view(), name='login-refresh'),
    path('me/', views.MeView.as_view(), name='me'),
]
