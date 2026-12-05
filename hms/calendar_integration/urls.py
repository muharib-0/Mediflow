from django.urls import path

from . import views

urlpatterns = [
    path('status/', views.CalendarStatusView.as_view(), name='calendar-status'),
    path('connect/', views.CalendarConnectView.as_view(), name='calendar-connect'),
    path('complete/', views.CalendarCompleteView.as_view(), name='calendar-complete'),
    path('disconnect/', views.CalendarDisconnectView.as_view(), name='calendar-disconnect'),
]
