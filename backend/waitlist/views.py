
import csv
import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.mail import send_mail
from django.db import IntegrityError
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .utils import sanitize_csv_cell

logger = logging.getLogger(__name__)

from .models import (
    ParticipationPreference,
    RegistrationActivity,
    ResearchInterest,
    WaitlistRegistration,
)

from .serializers import (
    AdminRegistrationDetailSerializer,
    AdminRegistrationListSerializer,
    AdminRegistrationUpdateSerializer,
    ParticipationPreferenceSerializer,
    ResearchInterestSerializer,
    WaitlistConfirmationSerializer,
    WaitlistRegistrationCreateSerializer,
)


def _apply_registration_filters(queryset, params):
    """Shared filter helper for both admin registration listing and CSV export."""
    search = (params.get('search') or '').strip()

    if search:
        queryset = queryset.filter(
            Q(registration_id__icontains=search)
            | Q(full_name__icontains=search)
            | Q(email__icontains=search)
            | Q(university_institution__icontains=search)
            | Q(country__icontains=search)
            | Q(specific_topics__icontains=search)
            | Q(keywords__icontains=search)
        )

    country = (params.get('country') or '').strip()
    if country:
        queryset = queryset.filter(country__iexact=country)

    institution = (params.get('institution') or '').strip()
    if institution:
        queryset = queryset.filter(
            university_institution__iexact=institution
        )

    domain = (params.get('domain') or '').strip()
    if domain:
        queryset = queryset.filter(
            Q(research_domains__slug__iexact=domain)
            | Q(research_domains__name__iexact=domain)
        )

    role = (params.get('role') or '').strip()
    if role:
        queryset = queryset.filter(current_role__iexact=role)

    reg_status = (params.get('status') or '').strip().lower()
    if reg_status in ('new', 'reviewed', 'invited'):
        queryset = queryset.filter(status=reg_status)

    return queryset.distinct()


def _send_confirmation_email(registration: WaitlistRegistration) -> bool:
    """Send early-access confirmation email; fail softly if SMTP is not configured."""

    base_url = getattr(
        settings,
        'SITE_BASE_URL',
        'http://127.0.0.1:8000'
    ).rstrip('/')

    status_url = (
        f'{base_url}/success.html?id={registration.registration_id}'
        f'&token={registration.access_token}'
    )

    referral_url = (
        f'{base_url}/waitlist.html?ref={registration.referral_code}'
    )

    subject = (
        f'Welcome to the Researko Waitlist '
        f'({registration.registration_id})'
    )

    message = (
        f'Hi {registration.full_name},\n\n'
        f"You're on the list! Welcome to the Researko early-access community.\n\n"
        f'Your Registration Details:\n'
        f'- Registration ID: {registration.registration_id}\n'
        f'- Waitlist Position: #{registration.waitlist_position}\n'
        f'- Registered Email: {registration.email}\n'
        f'- Registered Date: {registration.created_at.strftime("%B %d, %Y")}\n\n'
        f'Check your confirmation anytime:\n{status_url}\n\n'
        f'Invite fellow researchers with your personal referral link:\n'
        f'{referral_url}\n\n'
        f'Research. Connect. Collaborate.\n'
        f'— The Researko Team\n'
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[registration.email],
            fail_silently=False,
        )
        return True

    except Exception:
        logger.exception(
            'Failed to send confirmation email for %s',
            registration.registration_id,
        )
        return False


# ============================================================
# PUBLIC WAITLIST API
# ============================================================

class WaitlistOptionsView(APIView):
    """Return selectable research domains and participation preferences."""

    permission_classes = [AllowAny]

    def get(self, request):
        domains = ResearchInterest.objects.all()
        preferences = ParticipationPreference.objects.all()

        return Response({
            'research_domains': ResearchInterestSerializer(
                domains,
                many=True
            ).data,

            'participation_preferences': ParticipationPreferenceSerializer(
                preferences,
                many=True
            ).data,

            'roles': [
                choice[0]
                for choice in WaitlistRegistration.ROLE_CHOICES
            ],

            'education_levels': [
                choice[0]
                for choice in WaitlistRegistration.EDUCATION_LEVEL_CHOICES
            ],
        })


class WaitlistRegisterView(APIView):
    """Create a new five-step waitlist registration."""

    # Public registration does not use authenticated browser sessions.
    # This prevents SessionAuthentication from enforcing CSRF on this
    # unauthenticated public endpoint.
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'register'

    def post(self, request):
        email = (
            request.data.get('email') or ''
        ).strip().lower()

        # Check duplicate email.
        if email and WaitlistRegistration.objects.filter(
            email__iexact=email
        ).exists():

            return Response(
                {
                    'detail': (
                        'This email address is already registered '
                        'on the Researko waitlist.'
                    ),

                    'errors': {
                        'email': [
                            'This email address is already registered '
                            'on the Researko waitlist.'
                        ]
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )

        # Validate registration data.
        serializer = WaitlistRegistrationCreateSerializer(
            data=request.data
        )

        if not serializer.is_valid():
            return Response(
                {
                    'detail': (
                        'Please review the highlighted fields '
                        'and try again.'
                    ),
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            registration = serializer.save()
        except IntegrityError:
            return Response(
                {
                    'detail': (
                        'This email address is already registered '
                        'on the Researko waitlist.'
                    ),
                    'errors': {
                        'email': [
                            'This email address is already registered '
                            'on the Researko waitlist.'
                        ]
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )

        email_sent = _send_confirmation_email(registration)

        if email_sent:
            registration.email_confirmation_sent = True
            registration.save(update_fields=['email_confirmation_sent'])
            RegistrationActivity.objects.create(
                registration=registration,
                action='email_confirmation_sent',
                actor='system',
                details=f'Confirmation email dispatched to {registration.email}.',
            )
        else:
            RegistrationActivity.objects.create(
                registration=registration,
                action='email_confirmation_failed',
                actor='system',
                details='Confirmation email could not be dispatched.',
            )

        return Response(
            WaitlistConfirmationSerializer(registration).data,
            status=status.HTTP_201_CREATED,
        )


class WaitlistStatusView(APIView):
    """
    Check an individual registration's status using both registration_id
    and its private access_token UUID so no public caller can enumerate
    other users.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        reg_id = (
            request.query_params.get('id') or ''
        ).strip().upper()

        token_raw = (
            request.query_params.get('token') or ''
        ).strip()

        if not reg_id or not token_raw:
            return Response(
                {
                    'detail': (
                        'Both registration ID and confirmation token '
                        'are required.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token_uuid = uuid.UUID(token_raw)

        except ValueError:
            return Response(
                {'detail': 'Invalid confirmation token.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        registration = (
            WaitlistRegistration.objects.prefetch_related(
                'research_domains',
                'participation_preferences',
            )
            .filter(
                registration_id=reg_id,
                access_token=token_uuid
            )
            .first()
        )

        if not registration:
            return Response(
                {
                    'detail': (
                        'No matching waitlist registration was found.'
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            WaitlistConfirmationSerializer(registration).data
        )


# ============================================================
# ADMIN SESSION AND AUTHENTICATION
# ============================================================

@method_decorator(ensure_csrf_cookie, name='dispatch')
class AdminSessionView(APIView):
    """Inspect current admin authentication state and issue a CSRF cookie."""

    permission_classes = [AllowAny]

    def get(self, request):
        is_admin = bool(
            request.user.is_authenticated
            and request.user.is_staff
        )

        return Response({
            'authenticated': is_admin,

            'username': (
                request.user.get_username()
                if is_admin else None
            ),

            'is_superuser': (
                bool(request.user.is_superuser)
                if is_admin else False
            ),
        })


class AdminLoginView(APIView):
    """Authenticate an administrator using Django's built-in session auth."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'admin_login'

    def post(self, request):
        username = (
            request.data.get('username') or ''
        ).strip()

        password = request.data.get('password') or ''

        if not username or not password:
            return Response(
                {
                    'detail': (
                        'Username and password are required.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is None:
            return Response(
                {'detail': 'Invalid administrator credentials.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_staff:
            return Response(
                {
                    'detail': (
                        'This account does not have administrator '
                        'permissions.'
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        login(request, user)

        return Response({
            'authenticated': True,
            'username': user.get_username(),
            'is_superuser': user.is_superuser,
        })


class AdminLogoutView(APIView):
    """Log out the current administrator session."""

    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)

        return Response({
            'authenticated': False
        })


# ============================================================
# ADMIN REGISTRATION MANAGEMENT
# ============================================================

class AdminRegistrationsListView(APIView):
    """Admin-only searchable, filterable, paginated list of registrations."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        base_qs = (
            WaitlistRegistration.objects.prefetch_related(
                'research_domains',
                'participation_preferences',
            )
            .all()
            .order_by('-created_at')
        )

        filtered_qs = _apply_registration_filters(
            base_qs,
            request.query_params
        )

        try:
            page = max(
                1,
                int(request.query_params.get('page', 1))
            )
        except ValueError:
            page = 1

        try:
            page_size = min(
                100,
                max(
                    1,
                    int(request.query_params.get('page_size', 25))
                )
            )
        except ValueError:
            page_size = 25

        total_count = filtered_qs.count()

        total_pages = max(
            1,
            (total_count + page_size - 1) // page_size
        )

        if page > total_pages:
            page = total_pages

        start = (page - 1) * page_size

        items = filtered_qs[
            start:start + page_size
        ]

        return Response({
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,

            'results': AdminRegistrationListSerializer(
                items,
                many=True
            ).data,
        })


class AdminRegistrationDetailView(APIView):
    """Admin-only detail view and status/notes updater for a registration."""

    permission_classes = [IsAdminUser]

    def get(self, request, registration_id: str):
        registration = get_object_or_404(
            WaitlistRegistration.objects.prefetch_related(
                'research_domains',
                'participation_preferences',
                'activities',
            ),
            registration_id=registration_id.upper(),
        )

        return Response(
            AdminRegistrationDetailSerializer(registration).data
        )

    def patch(self, request, registration_id: str):
        registration = get_object_or_404(
            WaitlistRegistration,
            registration_id=registration_id.upper(),
        )

        old_status = registration.status

        serializer = AdminRegistrationUpdateSerializer(
            registration,
            data=request.data,
            partial=True,
        )

        if not serializer.is_valid():
            return Response(
                {
                    'detail': 'Invalid update data.',
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        updated = serializer.save()

        if old_status != updated.status:
            RegistrationActivity.objects.create(
                registration=updated,
                action='status_changed',
                actor=request.user.get_username(),
                details=(
                    f'Status updated from "{old_status}" '
                    f'to "{updated.status}".'
                ),
            )

        elif 'admin_notes' in serializer.validated_data:
            RegistrationActivity.objects.create(
                registration=updated,
                action='notes_updated',
                actor=request.user.get_username(),
                details='Administrator notes updated.',
            )

        return Response(
            AdminRegistrationDetailSerializer(updated).data
        )


# ============================================================
# ADMIN ANALYTICS
# ============================================================

class AdminAnalyticsView(APIView):
    """Admin-only aggregated waitlist analytics and filter facets."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        now = timezone.now()

        today_start = now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        week_start = today_start - timedelta(days=6)

        two_weeks_start = today_start - timedelta(days=13)

        all_regs = WaitlistRegistration.objects.all()

        total = all_regs.count()

        today_count = all_regs.filter(
            created_at__gte=today_start
        ).count()

        week_count = all_regs.filter(
            created_at__gte=week_start
        ).count()

        status_rows = (
            all_regs.values('status')
            .annotate(count=Count('id'))
            .order_by('status')
        )

        status_breakdown = {
            'new': 0,
            'reviewed': 0,
            'invited': 0
        }

        for row in status_rows:
            status_breakdown[row['status']] = (
                status_breakdown.get(row['status'], 0) + row['count']
            )

        country_distribution = list(
            all_regs.values('country')
            .annotate(count=Count('id'))
            .order_by('-count', 'country')[:12]
        )

        university_distribution = list(
            all_regs.values('university_institution')
            .annotate(count=Count('id'))
            .order_by('-count', 'university_institution')[:12]
        )

        domain_distribution = list(
            ResearchInterest.objects.annotate(
                count=Count('registrations')
            )
            .values('name', 'slug', 'count')
            .order_by('-count', 'name')
        )

        role_distribution = list(
            all_regs.values('current_role')
            .annotate(count=Count('id'))
            .order_by('-count', 'current_role')
        )

        participation_distribution = list(
            ParticipationPreference.objects.annotate(
                count=Count('registrations')
            )
            .values('name', 'slug', 'count')
            .order_by('-count', 'name')
        )

        discovery_distribution = list(
            all_regs.values('discovery_source')
            .annotate(count=Count('id'))
            .order_by('-count', 'discovery_source')[:10]
        )

        daily_rows = (
            all_regs.filter(
                created_at__gte=two_weeks_start
            )
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        daily_map = {
            row['day'].isoformat(): row['count']
            for row in daily_rows
            if row['day']
        }

        daily_trend = []

        for offset in range(14):
            day_date = (
                two_weeks_start + timedelta(days=offset)
            ).date()

            iso = day_date.isoformat()

            daily_trend.append({
                'date': iso,
                'count': daily_map.get(iso, 0)
            })

        countries = sorted(
            set(
                all_regs.values_list(
                    'country',
                    flat=True
                )
            )
        )

        institutions = sorted(
            set(
                all_regs.values_list(
                    'university_institution',
                    flat=True
                )
            )
        )

        roles = [
            choice[0]
            for choice in WaitlistRegistration.ROLE_CHOICES
        ]

        domains = list(
            ResearchInterest.objects.values(
                'name',
                'slug'
            ).order_by('display_order')
        )

        return Response({
            'summary': {
                'total_registrations': total,
                'registrations_today': today_count,
                'registrations_this_week': week_count,
                'status_breakdown': status_breakdown,
            },

            'country_distribution': country_distribution,
            'university_distribution': university_distribution,
            'domain_distribution': domain_distribution,
            'role_distribution': role_distribution,
            'participation_distribution': participation_distribution,
            'discovery_distribution': discovery_distribution,
            'daily_trend': daily_trend,

            'filter_options': {
                'countries': countries,
                'institutions': institutions,
                'roles': roles,
                'domains': domains,
            },
        })


# ============================================================
# ADMIN CSV EXPORT
# ============================================================

class AdminExportCSVView(APIView):
    """Admin-only CSV export respecting active query filters."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        base_qs = (
            WaitlistRegistration.objects.prefetch_related(
                'research_domains',
                'participation_preferences',
            )
            .select_related('referred_by')
            .all()
            .order_by('-created_at')
        )

        queryset = _apply_registration_filters(
            base_qs,
            request.query_params
        )

        timestamp = timezone.now().strftime(
            '%Y%m%d-%H%M%S'
        )

        response = HttpResponse(
            content_type='text/csv; charset=utf-8'
        )

        response['Content-Disposition'] = (
            f'attachment; filename="researko-waitlist-{timestamp}.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            'Registration ID',
            'Waitlist Position',
            'Status',
            'Full Name',
            'Email',
            'Country',
            'City',
            'University / Institution',
            'Current Role',
            'Education Level',
            'Degree',
            'Department',
            'Academic Institution',
            'Graduation Year',
            'Academic Status',
            'Research Domains',
            'Other Research Domain',
            'Specific Topics',
            'Keywords',
            'Current Project',
            'Participation Preferences',
            'Biggest Challenge',
            'LinkedIn',
            'Google Scholar',
            'ORCID iD',
            'Personal Website',
            'GitHub',
            'Discovery Source',
            'Most Excited Feature',
            'Receive Updates',
            'Referral Code',
            'Referred By',
            'Referral Count',
            'Registered At (UTC)',
        ])

        for reg in queryset:
            writer.writerow([
                sanitize_csv_cell(reg.registration_id),
                reg.waitlist_position,
                sanitize_csv_cell(reg.status),
                sanitize_csv_cell(reg.full_name),
                sanitize_csv_cell(reg.email),
                sanitize_csv_cell(reg.country),
                sanitize_csv_cell(reg.city),
                sanitize_csv_cell(reg.university_institution),
                sanitize_csv_cell(reg.current_role),
                sanitize_csv_cell(reg.education_level),
                sanitize_csv_cell(reg.degree),
                sanitize_csv_cell(reg.department),
                sanitize_csv_cell(reg.academic_institution),
                reg.graduation_year or '',
                sanitize_csv_cell(reg.academic_status),
                sanitize_csv_cell(
                    '; '.join(
                        d.name
                        for d in reg.research_domains.all()
                    )
                ),
                sanitize_csv_cell(reg.other_research_domain),
                sanitize_csv_cell(reg.specific_topics),
                sanitize_csv_cell(reg.keywords),
                sanitize_csv_cell(reg.current_project),
                sanitize_csv_cell(
                    '; '.join(
                        p.name
                        for p in reg.participation_preferences.all()
                    )
                ),
                sanitize_csv_cell(reg.biggest_challenge),
                sanitize_csv_cell(reg.linkedin_url),
                sanitize_csv_cell(reg.google_scholar_url),
                sanitize_csv_cell(reg.orcid_id),
                sanitize_csv_cell(reg.personal_website),
                sanitize_csv_cell(reg.github_url),
                sanitize_csv_cell(reg.discovery_source),
                sanitize_csv_cell(reg.most_excited_feature),
                'Yes' if reg.receive_updates else 'No',
                sanitize_csv_cell(reg.referral_code),
                sanitize_csv_cell(
                    reg.referred_by.registration_id
                    if reg.referred_by else ''
                ),
                reg.referrals.count(),
                reg.created_at.isoformat(),
            ])

        return response
