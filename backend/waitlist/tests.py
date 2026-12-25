from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from .models import (
    ParticipationPreference,
    RegistrationActivity,
    ResearchInterest,
    WaitlistRegistration,
)


def build_valid_payload(email='ada.lovelace@ox.ac.uk', **overrides):
    payload = {
        'full_name': 'Ada Lovelace',
        'email': email,
        'country': 'United Kingdom',
        'city': 'Oxford',
        'university_institution': 'University of Oxford',
        'current_role': 'PhD Scholar',
        'education_level': 'PhD',
        'degree': 'DPhil in Computer Science',
        'department': 'Department of Computer Science',
        'academic_institution': 'University of Oxford',
        'graduation_year': 2027,
        'academic_status': 'PhD',
        'research_domains': ['artificial-intelligence', 'mathematics'],
        'other_research_domain': '',
        'specific_topics': 'Symbolic computation and neural reasoning',
        'keywords': 'ai, symbolic, reasoning',
        'current_project': 'Formalizing algorithmic discovery pipelines.',
        'participation_preferences': [
            'discover-research-papers',
            'find-research-collaborators',
        ],
        'biggest_challenge': 'Finding collaborators outside my immediate department.',
        'linkedin_url': 'https://linkedin.com/in/adalovelace',
        'google_scholar_url': 'https://scholar.google.com/citations?user=demo123',
        'orcid_id': '0000-0002-1825-0097',
        'personal_website': 'https://adalovelace.example.org',
        'github_url': 'https://github.com/adalovelace',
        'discovery_source': 'University / Lab Colleague',
        'most_excited_feature': 'Global Collaboration',
        'receive_updates': True,
        'privacy_consent': True,
    }
    payload.update(overrides)
    return payload


@override_settings(SECURE_SSL_REDIRECT=False)
class WaitlistPlatformTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@researko.org',
            password='StrongPassword123!',
        )
        self.regular_user = User.objects.create_user(
            username='viewer',
            email='viewer@researko.org',
            password='ViewerPassword123!',
        )

    def test_seeded_taxonomy_present(self):
        self.assertEqual(ResearchInterest.objects.count(), 16)
        self.assertEqual(ParticipationPreference.objects.count(), 8)

    def test_public_options_endpoint(self):
        res = self.client.get('/api/waitlist/options/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['research_domains']), 16)
        self.assertEqual(len(res.data['participation_preferences']), 8)

    def test_registration_success_email_and_status_lookup(self):
        res = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(),
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        reg_id = res.data['registration_id']
        token = res.data['access_token']
        self.assertTrue(reg_id.startswith('RSK-'))
        self.assertEqual(res.data['waitlist_position'], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(reg_id, mail.outbox[0].subject)

        # Valid token lookup succeeds
        status_res = self.client.get(f'/api/waitlist/status/?id={reg_id}&token={token}')
        self.assertEqual(status_res.status_code, status.HTTP_200_OK)
        self.assertEqual(status_res.data['email'], 'ada.lovelace@ox.ac.uk')

        # Missing or wrong token does not expose record
        bad_res = self.client.get(f'/api/waitlist/status/?id={reg_id}&token=00000000-0000-0000-0000-000000000000')
        self.assertEqual(bad_res.status_code, status.HTTP_404_NOT_FOUND)
        no_token_res = self.client.get(f'/api/waitlist/status/?id={reg_id}')
        self.assertEqual(no_token_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_email_prevented_case_insensitively(self):
        first = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(email='Researcher@MIT.edu'),
            format='json',
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(email='researcher@mit.edu'),
            format='json',
        )
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)

    def test_validation_rejects_missing_consent_and_invalid_orcid(self):
        res = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(privacy_consent=False, orcid_id='invalid-orcid'),
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('privacy_consent', res.data['errors'])
        self.assertIn('orcid_id', res.data['errors'])

    def test_referral_tracking_and_position_ordering(self):
        user_a = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(email='alice@stanford.edu', full_name='Alice Chen'),
            format='json',
        )
        self.assertEqual(user_a.status_code, status.HTTP_201_CREATED)
        ref_code = user_a.data['referral_code']

        user_b = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(
                email='bob@ethz.ch',
                full_name='Bob Weber',
                country='Switzerland',
                university_institution='ETH Zurich',
                referral_code_used=ref_code,
            ),
            format='json',
        )
        self.assertEqual(user_b.status_code, status.HTTP_201_CREATED)
        self.assertEqual(user_b.data['waitlist_position'], 2)

        alice_record = WaitlistRegistration.objects.get(registration_id=user_a.data['registration_id'])
        self.assertEqual(alice_record.referral_count, 1)

    def test_admin_endpoints_require_staff_auth(self):
        # Unauthenticated
        self.assertIn(
            self.client.get('/api/admin/registrations/').status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertIn(
            self.client.get('/api/admin/analytics/').status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertIn(
            self.client.get('/api/admin/export/').status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

        # Non-staff user rejected
        login_res = self.client.post(
            '/api/admin/login/',
            {'username': 'viewer', 'password': 'ViewerPassword123!'},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_workflow_analytics_filters_status_and_csv_export(self):
        reg1 = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(
                email='one@mit.edu',
                full_name='=FormulaName',
                country='United States',
                university_institution='MIT',
                current_role='Professor',
            ),
            format='json',
        ).data
        self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(
                email='two@ox.ac.uk',
                full_name='Maya Lin',
                country='United Kingdom',
                university_institution='Oxford',
                current_role='Student',
                research_domains=['biotechnology'],
            ),
            format='json',
        )

        # Staff login
        login_res = self.client.post(
            '/api/admin/login/',
            {'username': 'admin', 'password': 'StrongPassword123!'},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

        # Analytics check
        analytics = self.client.get('/api/admin/analytics/')
        self.assertEqual(analytics.status_code, status.HTTP_200_OK)
        self.assertEqual(analytics.data['summary']['total_registrations'], 2)

        # Filter by domain & country
        filtered = self.client.get('/api/admin/registrations/?country=United%20Kingdom&domain=biotechnology')
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(filtered.data['count'], 1)
        self.assertEqual(filtered.data['results'][0]['email'], 'two@ox.ac.uk')

        # Update status via PATCH
        patch_res = self.client.patch(
            f'/api/admin/registrations/{reg1["registration_id"]}/',
            {'status': 'invited', 'admin_notes': 'Founding cohort invite'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data['status'], 'invited')
        self.assertTrue(any(a['action'] == 'status_changed' for a in patch_res.data['activities']))

        # CSV export & formula injection protection
        csv_res = self.client.get('/api/admin/export/')
        self.assertEqual(csv_res.status_code, status.HTTP_200_OK)
        self.assertIn('text/csv', csv_res['Content-Type'])
        csv_body = csv_res.content.decode('utf-8')
        self.assertIn("'=FormulaName", csv_body)
        self.assertIn('two@ox.ac.uk', csv_body)

    def test_frontend_routes_serve_cleanly(self):
        routes = [
            '/',
            '/waitlist.html',
            '/success.html',
            '/faq.html',
            '/privacy.html',
            '/terms.html',
            '/css/style.css',
            '/js/theme.js',
            '/js/registration.js',
            '/health/',
        ]
        for route in routes:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f'Expected 200 OK for {route}')

    def test_dashboard_page_requires_staff_session(self):
        res = self.client.get('/dashboard/')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/admin/login/', res['Location'])

        self.client.force_login(self.regular_user)
        self.assertEqual(self.client.get('/dashboard/').status_code, 403)

        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get('/dashboard/').status_code, 200)

    def test_duplicate_email_integrity_error_returns_conflict(self):
        with patch(
            'waitlist.views.WaitlistRegistrationCreateSerializer.create',
            side_effect=IntegrityError('duplicate key'),
        ):
            res = self.client.post(
                '/api/waitlist/register/',
                build_valid_payload(),
                format='json',
            )
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('email', res.data['errors'])

    def test_email_failure_is_audited(self):
        with patch('waitlist.views._send_confirmation_email', return_value=False):
            res = self.client.post(
                '/api/waitlist/register/',
                build_valid_payload(),
                format='json',
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        registration = WaitlistRegistration.objects.get(
            registration_id=res.data['registration_id']
        )
        self.assertFalse(registration.email_confirmation_sent)
        self.assertTrue(
            registration.activities.filter(
                action='email_confirmation_failed'
            ).exists()
        )

    def test_admin_csv_action_sanitizes_and_bulk_status_audits(self):
        first = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(
                email='formula@example.edu',
                full_name='=HYPERLINK("http://evil.example","click")',
            ),
            format='json',
        ).data
        second = self.client.post(
            '/api/waitlist/register/',
            build_valid_payload(email='second@example.edu'),
            format='json',
        ).data

        changelist_url = reverse('admin:waitlist_waitlistregistration_changelist')
        self.client.force_login(self.admin_user)

        csv_res = self.client.post(
            changelist_url,
            {
                'action': 'export_selected_csv',
                '_selected_action': [
                    WaitlistRegistration.objects.get(
                        registration_id=first['registration_id']
                    ).pk
                ],
            },
        )
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("'=HYPERLINK", csv_res.content.decode('utf-8'))

        bulk_res = self.client.post(
            changelist_url,
            {
                'action': 'mark_invited',
                '_selected_action': [
                    WaitlistRegistration.objects.get(
                        registration_id=second['registration_id']
                    ).pk,
                ],
            },
        )
        self.assertEqual(bulk_res.status_code, 302)
        updated = WaitlistRegistration.objects.get(
            registration_id=second['registration_id']
        )
        self.assertEqual(updated.status, 'invited')
        self.assertTrue(
            RegistrationActivity.objects.filter(
                registration=updated,
                action='status_changed',
            ).exists()
        )

    def test_csrf_settings_and_enforced_https_admin_flow(self):
        from django.conf import settings
        from django.test import override_settings

        # Referrer-Policy must be 'same-origin' so HTTPS same-origin CSRF checks work.
        self.assertEqual(settings.SECURE_REFERRER_POLICY, 'same-origin')
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, 'Lax')
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, 'Lax')

        csrf_client = APIClient(enforce_csrf_checks=True)
        https_origin = 'https://researko.onrender.com'

        with override_settings(
            ALLOWED_HOSTS=['localhost', '127.0.0.1', 'testserver', 'researko.onrender.com'],
            CSRF_TRUSTED_ORIGINS=[https_origin],
            SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'),
        ):
            # 1. Django Admin login form strictly enforces CSRF on HTTPS POSTs.
            no_csrf_admin = csrf_client.post(
                '/admin/login/?next=/dashboard/',
                {'username': 'admin', 'password': 'StrongPassword123!'},
                HTTP_HOST='researko.onrender.com',
                HTTP_ORIGIN=https_origin,
                HTTP_X_FORWARDED_PROTO='https',
            )
            self.assertEqual(no_csrf_admin.status_code, status.HTTP_403_FORBIDDEN)

            # 2. Fetch CSRF cookie via /api/admin/session/ and verify untrusted Origin is rejected.
            sess_res = csrf_client.get(
                '/api/admin/session/',
                HTTP_HOST='researko.onrender.com',
                HTTP_X_FORWARDED_PROTO='https',
            )
            self.assertEqual(sess_res.status_code, status.HTTP_200_OK)
            csrf_token = csrf_client.cookies['csrftoken'].value

            bad_origin = csrf_client.post(
                '/admin/login/?next=/dashboard/',
                {
                    'username': 'admin',
                    'password': 'StrongPassword123!',
                    'csrfmiddlewaretoken': csrf_token,
                },
                HTTP_HOST='researko.onrender.com',
                HTTP_ORIGIN='https://evil.example.com',
                HTTP_X_FORWARDED_PROTO='https',
            )
            self.assertEqual(bad_origin.status_code, status.HTTP_403_FORBIDDEN)

            # 3. Trusted HTTPS Origin + valid CSRF token succeeds on /admin/login/.
            ok_admin_login = csrf_client.post(
                '/admin/login/?next=/dashboard/',
                {
                    'username': 'admin',
                    'password': 'StrongPassword123!',
                    'csrfmiddlewaretoken': csrf_token,
                },
                HTTP_HOST='researko.onrender.com',
                HTTP_ORIGIN=https_origin,
                HTTP_X_FORWARDED_PROTO='https',
            )
            self.assertEqual(ok_admin_login.status_code, 302)
            self.assertEqual(ok_admin_login['Location'], '/dashboard/')

            # 4. Authorized dashboard access succeeds.
            dash_res = csrf_client.get(
                '/dashboard/',
                HTTP_HOST='researko.onrender.com',
                HTTP_X_FORWARDED_PROTO='https',
            )
            self.assertEqual(dash_res.status_code, 200)

            # 5. Authenticated DRF logout without CSRF token is rejected (403).
            no_csrf_logout = csrf_client.post(
                '/api/admin/logout/',
                {},
                format='json',
                HTTP_HOST='researko.onrender.com',
                HTTP_ORIGIN=https_origin,
                HTTP_X_FORWARDED_PROTO='https',
            )
            self.assertEqual(no_csrf_logout.status_code, status.HTTP_403_FORBIDDEN)

            # 6. CSRF-protected logout succeeds using refreshed cookie token.
            csrf_after_login = csrf_client.cookies['csrftoken'].value
            logout_res = csrf_client.post(
                '/api/admin/logout/',
                {},
                format='json',
                HTTP_HOST='researko.onrender.com',
                HTTP_ORIGIN=https_origin,
                HTTP_X_FORWARDED_PROTO='https',
                HTTP_X_CSRFTOKEN=csrf_after_login,
            )
            self.assertEqual(logout_res.status_code, status.HTTP_200_OK)
            self.assertFalse(logout_res.data['authenticated'])

