from django.conf import settings
from django.contrib import admin
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path, re_path, reverse_lazy
from django.views.generic import TemplateView
from django.views.static import serve


class StaffTemplateView(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    login_url = reverse_lazy('admin:login')

    def test_func(self):
        return self.request.user.is_staff


def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return JsonResponse({'status': 'ok'})
    except Exception:
        return JsonResponse({'status': 'unavailable'}, status=503)


urlpatterns = [
    path('health/', health_check, name='health'),
    path('admin/', admin.site.urls),
    path('api/', include('waitlist.urls')),

    # Public and admin frontend pages
    path('', TemplateView.as_view(template_name='index.html'), name='home'),
    path('index.html', TemplateView.as_view(template_name='index.html')),
    path('waitlist/', TemplateView.as_view(template_name='waitlist.html'), name='waitlist'),
    path('waitlist.html', TemplateView.as_view(template_name='waitlist.html')),
    path('success/', TemplateView.as_view(template_name='success.html'), name='success'),
    path('success.html', TemplateView.as_view(template_name='success.html')),
    path('faq/', TemplateView.as_view(template_name='faq.html'), name='faq'),
    path('faq.html', TemplateView.as_view(template_name='faq.html')),
    path('privacy/', TemplateView.as_view(template_name='privacy.html'), name='privacy'),
    path('privacy.html', TemplateView.as_view(template_name='privacy.html')),
    path('terms/', TemplateView.as_view(template_name='terms.html'), name='terms'),
    path('terms.html', TemplateView.as_view(template_name='terms.html')),
    path('dashboard/', StaffTemplateView.as_view(template_name='admin-dashboard.html'), name='dashboard'),
    path('admin-dashboard.html', StaffTemplateView.as_view(template_name='admin-dashboard.html')),
]

if settings.SERVE_STATIC_LOCALLY:
    urlpatterns += [
        re_path(r'^css/(?P<path>.*)$', serve, {'document_root': settings.FRONTEND_DIR / 'css'}),
        re_path(r'^js/(?P<path>.*)$', serve, {'document_root': settings.FRONTEND_DIR / 'js'}),
        re_path(r'^assets/(?P<path>.*)$', serve, {'document_root': settings.FRONTEND_DIR / 'assets'}),
    ]
