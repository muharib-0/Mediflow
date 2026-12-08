from django.conf import settings
from django.test.runner import DiscoverRunner
from django.test.utils import override_settings


class EagerCeleryTestRunner(DiscoverRunner):
    """Project test runner with a few speed and isolation tweaks.

    1. Celery tasks run inline, so no Redis broker or worker is needed.
       Celery reads its config live from Django settings (CELERY_* names, see
       hms_project/celery.py), so the Django setting is what has to change.
       Setting app.conf.task_always_eager directly is ignored.
    2. A fast password hasher. The real PBKDF2 hasher is deliberately slow,
       and the suite hashes passwords and OTP codes many times.
    3. No HTTPS redirect. Tests run with production settings (DEBUG off), but
       the test client speaks plain HTTP and would get 301s.
    4. A dummy (no-op) cache, so API throttle counters don't leak from one
       test into the next. Throttling tests switch a real cache back on with
       @override_settings(CACHES=...).
    """

    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        settings.CELERY_TASK_ALWAYS_EAGER = True
        settings.CELERY_TASK_EAGER_PROPAGATES = True
        settings.PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
        settings.SECURE_SSL_REDIRECT = False
        # override_settings (unlike assignment) fires setting_changed, which
        # resets Django's cache connections.
        self._cache_override = override_settings(
            CACHES={'default': {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'}},
            # No collectstatic in tests, so no manifest of hashed file names.
            STORAGES={
                'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
            },
        )
        self._cache_override.enable()

    def teardown_test_environment(self, **kwargs):
        self._cache_override.disable()
        super().teardown_test_environment(**kwargs)
