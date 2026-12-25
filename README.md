# Researko — Early-Access Waitlist Platform

**Research. Connect. Collaborate.**

Researko is a pre-launch research discovery and collaboration ecosystem designed to unite fragmented research resources, surface open research opportunities, connect scholars globally, and foster interdisciplinary community discussions.

---

## Architecture & Project Structure

```text
researko-waitlist/
├── frontend/
│   ├── index.html             # Public landing page (Nav, Hero, Problem, Solution, Process, Audience, CTA, FAQ, Footer)
│   ├── waitlist.html          # Five-step early-access registration flow
│   ├── success.html           # Registration confirmation, unique ID, position & referral sharing
│   ├── faq.html               # Dedicated FAQ page
│   ├── privacy.html           # Privacy Policy
│   ├── terms.html             # Terms of Service
│   ├── admin-dashboard.html   # Custom Admin Command Center (login-protected)
│   ├── css/
│   │   ├── style.css
│   │   ├── responsive.css
│   │   ├── form.css
│   │   └── dashboard.css
│   ├── js/
│   │   ├── main.js
│   │   ├── validation.js
│   │   ├── registration.js
│   │   ├── success.js
│   │   └── dashboard.js
│   └── assets/
│       └── favicon.svg
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── wsgi.py
│   │   └── asgi.py
│   ├── waitlist/
│   │   ├── models.py          # WaitlistRegistration, ResearchInterest, ParticipationPreference, RegistrationActivity
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── urls.py
│   │   ├── admin.py
│   │   ├── utils.py           # Shared CSV formula-injection sanitization
│   │   ├── tests.py
│   │   └── migrations/
│   ├── accounts/              # Placeholder app (not installed)
│   └── institutions/          # Placeholder app (not installed)
├── .env.example
├── .gitignore
└── README.md
```

---

## Key Features Implemented

1. **Public Landing Website (`/`)**
   - Smooth-scrolling navigation bar (`Home`, `Discover`, `Opportunities`, `Community`, `About`, `FAQ`, `Join Waitlist`).
   - Hero section with animated HTML5 Canvas research network graph and early-access cohort callout.
   - Problem cards, 4-module Solution showcase, 4-step How Researko Works process, 8 Audience cards, CTA banner, interactive FAQ accordion, and Footer.
2. **Five-Step Registration System (`/waitlist.html`)**
   - **Step 1:** Personal information (Full name, email, country, city, university/institution, current role).
   - **Step 2:** Academic background (Education level, degree, department, institution, graduation year, academic status).
   - **Step 3:** Research interests (Multiple selection across 16 domains + specific topics, keywords, optional current project).
   - **Step 4:** Platform participation (Multiple selection across 8 goals + research/collaboration challenge).
   - **Step 5:** Optional scholarly links (LinkedIn, Google Scholar, ORCID iD, personal website, GitHub), discovery source, most excited feature, launch updates opt-in, and privacy consent.
   - Client + server validation, session draft persistence, duplicate email prevention (`409 Conflict`), and referral tracking (`?ref=CODE`).
3. **Registration Confirmation (`/success.html`)**
   - Displays unique registration ID (`RSK-XXXXXX`), deterministic waitlist position, registered email, registration date, confirmation status, personal referral link, and social sharing.
   - Public status endpoint (`GET /api/waitlist/status/`) requires both `id` and private `token` UUID so no other user's information is exposed.
4. **Admin Dashboard (`/dashboard/` and `/admin/`)**
   - Protected by Django staff session authentication.
   - KPI overview (total, today, this week, invited count), 14-day trend chart, country/university/domain/role/participation/discovery distributions.
   - Searchable & filterable registration table (search, country, institution, domain, role, status), slide-over profile inspector, status updates (`new`, `reviewed`, `invited`), internal notes, audit log, and CSV export (`GET /api/admin/export/`) with spreadsheet formula injection sanitization.

---

## Local Development Setup

```powershell
# 1. Install dependencies (if not already installed globally)
pip install -r backend/requirements.txt

# 2. Create a local .env (DEBUG mode + development secret key)
Copy-Item .env.example .env

# 3. Apply database migrations (auto-seeds all 16 research domains & 8 participation preferences)
cd backend
python manage.py migrate

# 4. Create an administrator account for /dashboard/ and /admin/
python manage.py createsuperuser

# 5. Run the development server
python manage.py runserver
```

Open:
- Landing Page: `http://127.0.0.1:8000/`
- Five-Step Waitlist Form: `http://127.0.0.1:8000/waitlist.html`
- Admin Dashboard: `http://127.0.0.1:8000/dashboard/`
- Django Admin: `http://127.0.0.1:8000/admin/`

---

## Running Automated Tests

```powershell
cd backend
python manage.py test waitlist
```

---

## Production Configuration (PostgreSQL + Gunicorn)

1. Copy `.env.example` to `.env` in the project root and set:
   - `DJANGO_DEBUG=False` (required; `SECRET_KEY` is mandatory when DEBUG is off)
   - `DJANGO_SECRET_KEY=<64+ char random key>` (e.g. `python -c "import secrets; print(secrets.token_urlsafe(50))"`)
   - `DJANGO_ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com` (Render's `RENDER_EXTERNAL_HOSTNAME` is also added automatically)
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-service.onrender.com,https://yourdomain.com` (Render's `RENDER_EXTERNAL_URL` and `https://` `SITE_BASE_URL` are also added automatically)
   - `DJANGO_SECURE_SSL_REDIRECT=True` and `DJANGO_HSTS_SECONDS=31536000` once TLS is enforced at the proxy
   - `DATABASE_URL=postgres://user:password@host:5432/researko`
   - SMTP settings (`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`)
   - `SITE_BASE_URL=https://yourdomain.com`
   - `REGISTER_THROTTLE_RATE` / `ADMIN_LOGIN_THROTTLE_RATE` (tune for expected traffic)
2. Collect static files and migrate:
   ```bash
   cd backend
   python manage.py collectstatic --noinput
   python manage.py migrate
   python manage.py check --deploy
   ```
   Static assets (`css/`, `js/`, `assets/`) are collected with their prefixes and served by WhiteNoise with compression/caching; HTML templates are never collected into `staticfiles/`. Django's `static.serve` routes are only enabled locally/tests.
3. Start Gunicorn (managed by systemd, Docker, or a PaaS process manager):
   ```bash
   gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --access-logfile - --error-logfile -
   ```
4. Put a TLS-terminating reverse proxy (Nginx/Caddy/Cloudflare) in front of Gunicorn:
   - Forward `X-Forwarded-Proto: https` so `SECURE_PROXY_SSL_HEADER` and `SECURE_SSL_REDIRECT` work.
   - Add a Content-Security-Policy header (allow `https://fonts.googleapis.com` and `https://fonts.gstatic.com`; scripts/styles are same-origin).
   - Rate-limit `/api/waitlist/register/` and `/api/admin/login/` at the edge as well.
5. Production hardening checklist:
   - Use a shared cache (Redis/Memcached via `CACHES`) so DRF throttling is enforced across all Gunicorn workers; the default `LocMemCache` is per-process.
   - Pin exact dependency versions in `requirements.txt` (and audit with `pip-audit`).
   - Monitor `GET /health/` (DB connectivity check) and application logs; `RegistrationActivity` records registration, referral, email failure, and admin status changes.
   - Schedule automated PostgreSQL backups, restrict DB/network access, and rotate `DJANGO_SECRET_KEY`/SMTP credentials periodically.
   - Run `python manage.py check --deploy` in CI and confirm zero warnings before release.

## Security Notes

- `/dashboard/` and `/admin-dashboard.html` are staff-session protected; admin APIs enforce `IsAdminUser` + CSRF.
- Public status lookups require both `registration_id` and the private `access_token`; the token is stripped from the success page URL via `history.replaceState` and `Referrer-Policy: same-origin` is set so cross-origin referrers are stripped while same-origin HTTPS CSRF checks continue to work.
- Registration and admin-login endpoints have scoped rate limits; duplicate email races are handled via DB `IntegrityError` → `409 Conflict`.
- Waitlist positions are derived from the database-assigned primary key inside a transaction, avoiding concurrent `MAX()` races.
- CSV exports (API and Django Admin) neutralize spreadsheet formula injection (`=`, `+`, `-`, `@`, tab, CR).
