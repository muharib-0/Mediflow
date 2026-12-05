try:
    from .celery import app as celery_app
except ImportError:
    # Keeps local Django commands usable until the optional queue dependencies
    # are installed. Production must install celery/redis and run a worker.
    celery_app = None

__all__ = ('celery_app',)
