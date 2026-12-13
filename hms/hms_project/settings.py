"""
Django settings for Mediflow (HMS).

All configuration comes from environment variables, loaded from hms/.env in
development (see .env.example). Defaults are safe for production: DEBUG is off
and a missing SECRET_KEY is an error, not a silent fallback.
"""
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {'1', 'true', 'yes', 'on'}


def env_list(name, default=''):
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


DEBUG = env_bool('DEBUG', False)

SECRET_KEY = os.getenv('SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            'SECRET_KEY is not set. Set it in the environment, or set DEBUG=true for local development.'
        )
    SECRET_KEY = 'django-insecure-local-development-only'

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')  # e.g. https://api.example.com (for the admin)

INSTALLED_APPS = [
    'hms_project.apps.ProviderAdminConfig',  # Django admin, for Mediflow staff only
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',  # lets logout revoke refresh tokens
    'corsheaders',
    # Project apps
    'accounts.apps.AccountsConfig',
    'doctors.apps.DoctorsConfig',
    'patients.apps.PatientsConfig',
    'appointments.apps.AppointmentsConfig',
    'calendar_integration.apps.CalendarIntegrationConfig',
    'clinic.apps.ClinicConfig',
    'provider.apps.ProviderConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # Django admin CSS/JS in production
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'hms_project.tenancy.ClinicMiddleware',  # request.clinic from the X-Clinic header
]

ROOT_URLCONF = 'hms_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],  # only the admin's built-in templates are used
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'hms_project.wsgi.application'

# PostgreSQL only: the app uses ArrayField and partial unique indexes, which
# SQLite doesn't support. `docker compose up -d` starts one locally.
#
# Two ways to configure it:
# - DATABASE_URL: one connection string, as hosts like Neon give it
#   (postgresql://user:password@host/dbname?sslmode=require). Wins if set.
#   Use Neon's *unpooled* (direct) URL: its pooler doesn't mix well with
#   Django keeping connections open (CONN_MAX_AGE).
# - Otherwise the separate DB_* variables below (local development).
DB_CONN_MAX_AGE = int(os.getenv('DB_CONN_MAX_AGE', '60'))
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
if DATABASE_URL:
    # Options in the URL's query string (sslmode, channel_binding) become OPTIONS.
    DATABASES = {
        'default': dj_database_url.parse(DATABASE_URL, conn_max_age=DB_CONN_MAX_AGE, conn_health_checks=True),
    }
    DATABASES['default'].setdefault('OPTIONS', {}).setdefault('sslmode', os.getenv('DB_SSLMODE', 'require'))
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DB_NAME', 'hms_db'),
            'USER': os.getenv('DB_USER', 'postgres'),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', 'localhost'),
            'PORT': os.getenv('DB_PORT', '5432'),
            # Hosted Postgres (Neon, Supabase, Render) needs DB_SSLMODE=require.
            'OPTIONS': {'sslmode': os.getenv('DB_SSLMODE', 'prefer')},
            'CONN_MAX_AGE': DB_CONN_MAX_AGE,
            'CONN_HEALTH_CHECKS': True,
        }
    }

AUTH_USER_MODEL = 'accounts.User'
# Emails are unique per clinic, so login looks the user up within the request's clinic.
AUTHENTICATION_BACKENDS = ['accounts.backends.ClinicEmailBackend']
# Django warns when USERNAME_FIELD isn't globally unique; the backend above handles it.
SILENCED_SYSTEM_CHECKS = ['auth.W004']

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'  # the clinic's local time; slots are stored as local date + time
USE_I18N = True
USE_TZ = True

# Static files: only the Django admin's (the frontend is a separate Vite app).
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- HTTPS / cookies (production) ------------------------------------------
if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '3600'))
    SECURE_CONTENT_TYPE_NOSNIFF = True
    if env_bool('BEHIND_PROXY', False):
        # Only when a trusted proxy (Render, Railway, nginx) terminates TLS.
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# --- API layer (React frontend) --------------------------------------------
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'hms_project.tenancy.ClinicJWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    # Per-IP limits on the unauthenticated auth endpoints (ScopedRateThrottle
    # on those views). Counts live in the cache; use a shared cache such as
    # Redis when running more than one server process.
    'DEFAULT_THROTTLE_RATES': {
        'login': '10/minute',
        'register': '10/hour',
        'otp': '20/hour',
        'setup': '20/hour',  # setup-code redemption (provider/views.py)
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    # A used refresh token is revoked, so a stolen copy can't be replayed
    # after the real client has refreshed.
    'BLACKLIST_AFTER_ROTATION': True,
}

FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173')

# Vite's default dev port is 5173.
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173')
# The API uses Bearer tokens in a header, not cookies, so cross-origin
# credentials aren't needed. Leaving them off narrows what other origins can do.
CORS_ALLOW_CREDENTIALS = False
# The frontend names its clinic in this header (see hms_project/tenancy.py).
from corsheaders.defaults import default_headers  # noqa: E402

CORS_ALLOW_HEADERS = (*default_headers, 'x-clinic')

# --- Google Calendar --------------------------------------------------------
GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID', '').strip()
GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET', '').strip()
# Google redirects the browser to this React route, which finishes the flow
# through the API (see calendar_integration/views.py). Register this exact URL
# under "Authorized redirect URIs" in the Google Cloud console.
GOOGLE_REDIRECT_URI = os.getenv('GOOGLE_REDIRECT_URI', f'{FRONTEND_URL}/calendar/callback').strip()

# --- Email ------------------------------------------------------------------
# Booking/cancellation emails go through the serverless function in
# email_service/. It rejects requests without this shared secret.
# Empty URL = booking emails are skipped (normal for local development).
EMAIL_SERVICE_URL = os.getenv('EMAIL_SERVICE_URL', '')
EMAIL_SERVICE_TOKEN = os.getenv('EMAIL_SERVICE_TOKEN', '')

# Verification codes are sent by Django itself. The console backend prints
# them in the runserver terminal during local development.
EMAIL_BACKEND = os.getenv(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend',
)
EMAIL_HOST = os.getenv('EMAIL_HOST', '')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
# For an HTTP email API instead of SMTP, e.g. Brevo:
#   EMAIL_BACKEND=anymail.backends.brevo.EmailBackend and BREVO_API_KEY=...
ANYMAIL = {'BREVO_API_KEY': os.getenv('BREVO_API_KEY', '')}
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'Mediflow <no-reply@mediflow.local>')

# --- Celery (background tasks) ------------------------------------------------
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', CELERY_BROKER_URL)
CELERY_TASK_SERIALIZER = 'json'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
# CELERY_TASK_ALWAYS_EAGER=true runs tasks inline, so local development
# works without Redis or a worker. Tests always run eagerly (see TEST_RUNNER).
CELERY_TASK_ALWAYS_EAGER = env_bool('CELERY_TASK_ALWAYS_EAGER', False)
CELERY_TASK_EAGER_PROPAGATES = True
# Periodic jobs, run by `celery -A hms_project beat`.
CELERY_BEAT_SCHEDULE = {
    'cleanup-expired-slots': {
        'task': 'doctors.tasks.cleanup_expired_slots',
        'schedule': crontab(hour=3, minute=0),  # 03:00 in CELERY_TIMEZONE
    },
}

# --- Logging ----------------------------------------------------------------
# Everything at INFO and above goes to stdout, where hosting platforms and
# `docker logs` pick it up. Code uses logging.getLogger(__name__), not print().
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '{asctime} {levelname} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'simple'},
    },
    'root': {'handlers': ['console'], 'level': os.getenv('LOG_LEVEL', 'INFO')},
    'loggers': {
        'django': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        # runserver's "GET /api/... 200" request lines
        'django.server': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
    },
}

TEST_RUNNER = 'hms_project.test_runner.EagerCeleryTestRunner'
