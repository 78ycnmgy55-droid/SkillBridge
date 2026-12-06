import logging

from celery import shared_task

from bookings.models import Booking
from .services import create_booking_notification


logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
    name="notifications.create_booking_notification",
)
def create_booking_notification_task(self, booking_id, booking_status):
    try:
        booking = Booking.objects.select_related(
            "learner",
            "offering__mentor",
            "offering__skill",
        ).get(pk=booking_id)
        notification = create_booking_notification(booking, status=booking_status)
        return notification.pk if notification else None
    except Booking.DoesNotExist:
        logger.warning(
            "Skipping notification for deleted booking %s (%s).",
            booking_id,
            booking_status,
        )
        return None
    except Exception:
        logger.exception(
            "Notification task failed for booking %s (%s).",
            booking_id,
            booking_status,
        )
        raise