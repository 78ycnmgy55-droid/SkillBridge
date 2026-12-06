from notifications.services import schedule_booking_notification
from .models import Booking


BOOKING_TRANSITIONS = {
    "accept": {
        "actor": "mentor",
        "target_status": Booking.Status.ACCEPTED,
        "allowed_statuses": (Booking.Status.PENDING,),
        "verb": "accepted",
        "success_message": "Booking accepted.",
    },
    "reject": {
        "actor": "mentor",
        "target_status": Booking.Status.REJECTED,
        "allowed_statuses": (Booking.Status.PENDING,),
        "verb": "rejected",
        "success_message": "Booking rejected.",
    },
    "cancel": {
        "actor": "learner",
        "target_status": Booking.Status.CANCELLED,
        "allowed_statuses": (Booking.Status.PENDING, Booking.Status.ACCEPTED),
        "verb": "cancelled",
        "success_message": "Booking cancelled.",
    },
    "complete": {
        "actor": "mentor",
        "target_status": Booking.Status.COMPLETED,
        "allowed_statuses": (Booking.Status.ACCEPTED,),
        "verb": "completed",
        "success_message": "Booking marked complete.",
    },
}


class InvalidBookingTransition(Exception):
    pass


def transition_booking(booking, action):
    transition = BOOKING_TRANSITIONS[action]
    if booking.status not in transition["allowed_statuses"]:
        raise InvalidBookingTransition(
            f"A booking with status {booking.status} cannot be {transition['verb']}."
        )

    booking.status = transition["target_status"]
    booking.save(update_fields=("status", "updated_at"))
    schedule_booking_notification(booking)
    return booking