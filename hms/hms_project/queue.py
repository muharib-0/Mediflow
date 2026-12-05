"""Helpers for handing work to Celery safely."""
import logging

from django.db import transaction

logger = logging.getLogger(__name__)


def enqueue_on_commit(task, *args):
    """Queue `task.delay(*args)` once the current database transaction commits.

    Why after commit: queued before it, the worker can start before the row
    exists, or act on a row that is then rolled back.

    Why errors are only logged: the user's action (booking, registration) has
    already been committed. A broker outage, or a task error when tasks run
    eagerly in dev and tests, must not turn that success into a 500.
    """
    def send():
        try:
            task.delay(*args)
        except Exception:
            logger.exception('Could not queue task %s%r', task.name, args)

    transaction.on_commit(send)
