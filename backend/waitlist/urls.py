from django.urls import path

from .views import (
    AdminAnalyticsView,
    AdminExportCSVView,
    AdminLoginView,
    AdminLogoutView,
    AdminRegistrationDetailView,
    AdminRegistrationsListView,
    AdminSessionView,
    WaitlistOptionsView,
    WaitlistRegisterView,
    WaitlistStatusView,
)

urlpatterns = [
    # Public waitlist endpoints
    path('waitlist/options/', WaitlistOptionsView.as_view(), name='waitlist-options'),
    path('waitlist/register/', WaitlistRegisterView.as_view(), name='waitlist-register'),
    path('waitlist/status/', WaitlistStatusView.as_view(), name='waitlist-status'),

    # Admin session & dashboard endpoints
    path('admin/session/', AdminSessionView.as_view(), name='admin-session'),
    path('admin/login/', AdminLoginView.as_view(), name='admin-login'),
    path('admin/logout/', AdminLogoutView.as_view(), name='admin-logout'),
    path('admin/registrations/', AdminRegistrationsListView.as_view(), name='admin-registrations'),
    path(
        'admin/registrations/<str:registration_id>/',
        AdminRegistrationDetailView.as_view(),
        name='admin-registration-detail',
    ),
    path('admin/analytics/', AdminAnalyticsView.as_view(), name='admin-analytics'),
    path('admin/export/', AdminExportCSVView.as_view(), name='admin-export'),
]
