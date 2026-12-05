import logging

from celery import shared_task

from .models import Availability

logger = logging.getLogger(__name__)


@shared_task
def cleanup_expired_slots():
    """Nightly housekeeping (see CELERY_BEAT_SCHEDULE): drop past slots nobody used."""
    deleted = Availability.delete_expired_slots()
    logger.info('Deleted %s expired, unused availability slots', deleted)
    return deleted
