# Mediflow

A multi-clinic (SaaS) appointment system for hospitals and solo doctors. Each customer gets its own address (`/c/<slug>`) and fully separate data. Patients find approved doctors and book time slots. Doctors manage availability, run visits through a checked-in → in-progress → completed flow, write prescriptions, and see a patient's history with them.

![CI](https://github.com/muharib-0/Mediflow/actions/workflows/ci.yml/badge.svg)

## Live demo

| | |
|---|---|
| App | **https://mediflow-demo1.vercel.app** |
| Example clinic (solo practice) | https://mediflow-demo1.vercel.app/c/dr-madukar-g/ |
| API | https://mediflow-1mx0.onrender.com |

The API runs on a free plan that sleeps after 15 idle minutes, so **the first request can take about 50 seconds** while it wakes up. Demo data only: please don't enter real medical information.

## Stack

| Part | Technology |
|---|---|
| API | Django 5.2, Django REST Framework, Simple JWT (with refresh-token blacklist), served by gunicorn + WhiteNoise |
| Database | PostgreSQL (array fields, partial unique index); Neon in production |
| Background jobs | Celery + Redis (emails, calendar sync, nightly cleanup via Celery Beat) |
| Frontend | React 18, Vite, Tailwind CSS, React Router |
| Email | Verification codes and invites via Django (Brevo HTTP API in production, through django-anymail); booking emails via an AWS Lambda (Serverless Framework, Python 3.12) |
| Integrations | Google Calendar API (OAuth 2.0) |
| Hosting | Vercel (frontend), Render (API as a Docker container), Neon (Postgres) |
| CI | GitHub Actions: backend tests on Postgres, Lambda tests, frontend build, Docker image build + boot test |

## How the important parts work

**Booking without double-booking.** Booking locks the slot row (`SELECT … FOR UPDATE`) inside a transaction. A partial unique index (`UNIQUE (availability_id) WHERE status <> 'cancelled'`) is the database-level backstop. Because the index ignores cancelled appointments, a cancelled slot can be booked again while the cancelled appointment stays in the patient's record.

**Side effects after commit.** Confirmation emails and calendar events are Celery tasks queued with `transaction.on_commit`, so they never run for a booking that rolled back, and a slow external API never holds the slot lock. The tasks are safe to retry. If the email service is down, the booking still succeeds.

**Four layers.**

| Layer | Who | Where |
|---|---|---|
| Provider | Mediflow's own staff (accounts with no clinic) | `/provider` |
| Clinic admin | A hospital's admin, or a solo doctor who runs their practice | `/c/<slug>/manage` |
| Doctor | A clinic's doctors | `/c/<slug>/doctor/…` |
| Patient | A clinic's patients | `/c/<slug>/…` |

**Onboarding is sales-led.** There's no public "register your clinic" page. The provider creates a customer (hospital or solo practice) and gets a one-time setup code (hashed, 7-day expiry, rate-limited, single use). The customer redeems it at `/setup` and creates the owner account. Each new clinic starts with its own departments, plus fee grades for hospitals.

**Tenant isolation.** One database. Every user, department, fee grade, slot, appointment and audit row belongs to a clinic.
- **How a request finds its clinic.** The React app sends `X-Clinic: <slug>`, and `hms_project/tenancy.py` resolves it.
- **Logged-in users.** A signed-in user always works in their own clinic. A token used against another clinic is rejected.
- **What the header can do.** It only selects the public catalogue: directory, sign-up and login.
- **Ids from the client.** Related ids such as departments and fee grades are looked up within the clinic, so another clinic's id is a 400 or 404.
- **Accounts.** The same email can hold separate accounts at two clinics.
- **Provider staff.** They see counts, never medical records. Django admin is restricted to them.
- **Tests.** `clinic/tests_isolation.py` tries every cross-clinic route: listing, guessing ids, replaying tokens, linking another clinic's records, and a suspended clinic.

**Two kinds of practice.**
- *Hospital.*
  - The admin invites doctors by email. The invite is a single-use link that expires in 3 days, built on Django's password-reset tokens.
  - The admin sets each doctor's department, room and fee grade (e.g. Consultant / Senior Consultant / Head of Department).
  - Experience suggests a grade, and changing a grade's fee re-prices its doctors.
  - Doctors can't change their own department, room or fee.
- *Solo practice.* The owner is the practice's only doctor and also its admin. They set their own fee, room and specialty, with no approval step.

Doctors never sign themselves up; public registration is for patients only.

**Who can see medical data.** Patients only see a doctor who is approved and has finished their profile. A doctor can only see a patient's medical profile and earlier visits through a live (not cancelled) appointment with that patient, and only their own visits. Every such view is written to an append-only audit log (`PatientRecordAccess`).

**Appointment lifecycle.** Statuses only move forward (`confirmed → checked_in → in_progress → completed`, or `no_show`), with time rules: check-in only on the day, `completed`/`no_show` only after the start time. Only a confirmed appointment that hasn't started can be cancelled, by either the patient or the doctor.

**Auth.** Registration needs a 6-digit email code (stored hashed, 10-minute expiry, 5 attempts). Login, registration and code endpoints are rate-limited per IP. Logout revokes the refresh token, and a refresh token can't be reused after rotation.

**Google Calendar with JWT auth.** Google redirects to a React route, which posts the code and the signed `state` to the API with the user's token. The API only accepts a `state` issued to that same user, which blocks OAuth CSRF.

**Email Lambda.** It only accepts requests that carry a shared secret (`Authorization: Bearer …`), so it can't be used as an open relay. Every value is HTML-escaped.

## Project layout

```
hms/                    Django project
  accounts/             users, email verification, login/logout
  doctors/              doctor profiles + approval, availability slots
  appointments/         booking, lifecycle, prescriptions, audit log, Celery tasks
  patients/             patient profile, dashboard, health metrics
  calendar_integration/ Google OAuth + calendar events
  clinic/               the tenant (Clinic), clinic admin API, isolation tests
  provider/             provider API (customers, setup codes) and /api/setup/
  hms_project/          settings, tenancy (middleware + JWT pinning), Celery app, test runner
  Dockerfile            the production image (gunicorn; runs migrations on start)
email_service/          AWS Lambda for transactional email (+ tests)
frontend/               React app
  vercel.json           SPA fallback, so deep links like /c/<slug>/doctors survive a refresh
docker-compose.yml      local Postgres + Redis, and the API container
.github/workflows/      CI
```

## Running locally

Requirements: Python 3.12+, Node 20+, and Docker Desktop (or your own PostgreSQL).

Two ways to run the backend. Option A is for day-to-day coding (auto-reload); option B runs the same container image that production uses.

### Option A: Django on your machine, database in Docker

```bash
# 1. Database and Redis only (Compose publishes them on 5433 and 6380, so they
#    don't clash with a PostgreSQL or Redis already installed on your machine)
docker compose up -d postgres redis

# 2. Backend
cd hms
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
#    In .env set DB_PORT=5433 for the Compose database
#    (keep 5432 if you use your own PostgreSQL instead)
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver      # http://localhost:8000, admin at /admin/

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

### Option B: the whole backend in containers

```bash
docker compose up --build       # Postgres + Redis + the API image, API on http://localhost:8000
docker compose exec api python manage.py createsuperuser
```

The API container runs `migrate` and then gunicorn, exactly as in production. Code is baked into the image, so run `docker compose up --build` again after changing it. Then start the frontend as in step 3 of option A. `docker compose down` stops everything and keeps the data; `down -v` also deletes the database.

### Both options

With the defaults, Celery tasks run inline (`CELERY_TASK_ALWAYS_EAGER=true`), so no worker is needed. With `DEBUG=true`, emails (verification codes, invite links) are printed to the console: the `runserver` terminal, or `docker compose logs api`.

To run real background workers instead, set `CELERY_TASK_ALWAYS_EAGER=false` (and `CELERY_BROKER_URL=redis://127.0.0.1:6380/0` for the Compose Redis), then in two more terminals:

```bash
celery -A hms_project worker -l info    # on Windows add: -P solo
celery -A hms_project beat -l info      # nightly cleanup of unused past slots
```

**First run:**
1. `python manage.py createsuperuser` creates a *provider* account (no clinic).
2. Log in at `/provider/login` and create a customer.
3. Open `/setup` and enter the code.
4. You land in the new clinic at `/c/<slug>/`.

In a hospital, add doctors from **Doctors → Invite doctor**.

Upgrading an existing database: `migrate` moves all existing data into one clinic. Its address comes from the old clinic name, and the old superusers become that clinic's admins. Run `createsuperuser` afterwards for your provider account.

### Email Lambda (optional)

```bash
cd email_service
npm install
# Same token as EMAIL_SERVICE_TOKEN in hms/.env; dry run logs emails instead of sending.
# (PowerShell: $env:EMAIL_SERVICE_TOKEN="change-me-local-token"; $env:EMAIL_DRY_RUN="true")
EMAIL_SERVICE_TOKEN=change-me-local-token EMAIL_DRY_RUN=true npx serverless offline
# -> http://localhost:3000/dev/email
```

### Google Calendar (optional)

Create an OAuth client in Google Cloud (Calendar API enabled). Add `http://localhost:5173/calendar/callback` as an authorized redirect URI, then set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `hms/.env`.

## Deployment

```
Browser ──▶ Vercel (React build) ──▶ Render (API container) ──▶ Neon (Postgres)
                                              └──▶ Brevo (email API)
```

- **Frontend: Vercel.** Root directory `frontend`, build `npm run build`, output `dist`. One variable, `VITE_API_BASE_URL` (the API's URL, no trailing slash). Vite bakes it in at build time, so redeploy after changing it.
- **API: Render**, Docker runtime. Root directory `hms`, Dockerfile `./Dockerfile`, build context `.`. The image's start command runs `migrate`, then gunicorn on Render's `$PORT`.
- **Database: Neon.** Set `DATABASE_URL` to Neon's *direct* (unpooled) connection string. Its pooler doesn't mix well with Django keeping connections open (`CONN_MAX_AGE`).
- **Merging to `main` deploys** both services. CI runs on every pull request first.

API environment variables in production:

| Variable | Value |
|---|---|
| `DEBUG` | `false` |
| `SECRET_KEY` | a long random string |
| `ALLOWED_HOSTS` | the API host, e.g. `mediflow-1mx0.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://` + the API host (for the Django admin) |
| `BEHIND_PROXY` | `true` (Render terminates HTTPS) |
| `DATABASE_URL` | Neon's direct connection string |
| `FRONTEND_URL` | the Vercel URL (used in email links) |
| `CORS_ALLOWED_ORIGINS` | the Vercel URL(s), comma-separated |
| `EMAIL_BACKEND` | `anymail.backends.brevo.EmailBackend` (free hosts block outgoing SMTP) |
| `BREVO_API_KEY`, `DEFAULT_FROM_EMAIL` | Brevo key and a verified sender |
| `CELERY_TASK_ALWAYS_EAGER` | `true` (no worker on the free plan) |

The provider account is created once from a developer machine pointed at the production database (`DATABASE_URL=... python manage.py createsuperuser`), because Render's free plan has no shell.

## Tests

```bash
cd hms && python manage.py test                       # API, uses PostgreSQL
python -m unittest discover -s email_service          # Lambda (from repo root)
```

121 API tests. They cover clinic isolation (clinic A vs B), the provider and setup-code flow, the permission rules (patient A vs B, doctor X vs Y), cancel and rebook, concurrent-booking constraints, the status lifecycle, prescription validation, the audit log, email-after-commit behaviour, OAuth state checks, token revocation and rate limits.

CI (`.github/workflows/ci.yml`) runs four jobs on every pull request:
- the API tests on PostgreSQL, with a missing-migration check and Django's deploy checklist (`DEBUG=false`);
- the Lambda tests;
- the frontend build;
- a Docker job. It builds the production image, boots it with production settings against PostgreSQL, and checks that the admin page, its static files and the API respond.

## Known limitations / next steps

- The Symptom Checker page is a scripted demo, not a real assistant.
- Google OAuth tokens are stored unencrypted in the database. They should be encrypted at rest.
- Times use the clinic's time zone (`Asia/Kolkata`); the frontend assumes the browser is in the same zone.
- Doctors can only see their own visits with a patient. Sharing records between doctors would need patient consent, which isn't modelled.
- JWTs are kept in `localStorage`. httpOnly cookies would protect them better against XSS.
- The demo runs on free plans. The API sleeps when idle, and Celery runs inline (no worker or Beat), so the nightly slot cleanup doesn't run in production. Uploaded files (avatars) are lost on redeploy; production would use object storage.
- Planned: per-clinic branding, a Telegram booking bot on top of the same booking service, and AI agents.
