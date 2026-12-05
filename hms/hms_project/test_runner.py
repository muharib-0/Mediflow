from django.conf import settings
from django.test.runner import DiscoverRunner


class EagerCeleryTestRunner(DiscoverRunner):
    """Test runner with two speed/isolation tweaks.

    1. Celery tasks run inline, so no Redis broker or worker is needed.
       Celery reads its config live from Django settings (CELERY_* names, see
       hms_project/celery.py), so the Django setting is what has to change.
       Setting app.conf.task_always_eager directly is ignored.
    2. A fast password hasher. The real PBKDF2 hasher is deliberately slow,
       and the suite hashes passwords and OTP codes many times.
    3. No HTTPS redirect. Tests run with production settings (DEBUG off), but
       the test client speaks plain HTTP and would get 301s.
    """

    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        settings.CELERY_TASK_ALWAYS_EAGER = True
        settings.CELERY_TASK_EAGER_PROPAGATES = True
        settings.PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
        settings.SECURE_SSL_REDIRECT = False
