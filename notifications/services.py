import logging

from django.conf import settings
from django.db import transaction

from .models import Notification


logger = logging.getLogger(__name__)


def create_booking_notification(booking, status=None):
    skill_name = booking.offering.skill.name
    mentor = booking.offering.mentor
    booking_status = status or booking.status

    if booking_status == "PENDING":
        recipient = mentor
        title = "Booking requested"
        message = f"{booking.learner.username} requested a session for {skill_name}."
    elif booking_status == "ACCEPTED":
        recipient = booking.learner
        title = "Booking accepted"
        message = f"Your session for {skill_name} was accepted by {mentor.username}."
    elif booking_status == "REJECTED":
        recipient = booking.learner
        title = "Booking rejected"
        message = f"Your session for {skill_name} was rejected by {mentor.username}."
    elif booking_status == "CANCELLED":
        recipient = mentor
        title = "Booking cancelled"
        message = f"The session for {skill_name} was cancelled by {booking.learner.username}."
    elif booking_status == "COMPLETED":
        recipient = booking.learner
        title = "Booking completed"
        message = f"Your session for {skill_name} was completed by {mentor.username}."
    else:
        return None

    notification, _ = Notification.objects.get_or_create(
        event_key=f"booking:{booking.pk}:{booking_status}",
        defaults={
            "recipient": recipient,
            "title": title,
            "message": message,
        },
    )
    return notification


def schedule_booking_notification(booking):
    from .tasks import create_booking_notification_task

    booking_id = booking.pk
    booking_status = booking.status
    task_args = (booking_id, booking_status)

    if settings.CELERY_TASK_ALWAYS_EAGER:
        return create_booking_notification_task.apply(
            args=task_args,
            throw=settings.CELERY_TASK_EAGER_PROPAGATES,
        )

    def enqueue_notification():
        try:
            create_booking_notification_task.apply_async(
                args=task_args,
            )
        except Exception:
            logger.exception(
                "Could not enqueue notification for booking %s; trying synchronously.",
                booking_id,
            )
            try:
                create_booking_notification_task.apply(
                    args=task_args,
                    throw=True,
                )
            except Exception:
                logger.exception(
                    "Synchronous notification fallback failed for booking %s.",
                    booking_id,
                )
                raise

    transaction.on_commit(enqueue_notification)