from accounts.permissions import AnyGroupModelPermission, GroupModelPermission


class IsLearner(GroupModelPermission):
    message = "Only learners can create bookings."
    group_required = "Learners"
    permission_required = "bookings.add_booking"


class CanViewBookings(AnyGroupModelPermission):
    group_permissions = (
        ("Learners", "bookings.view_booking"),
        ("Mentors", "bookings.view_booking"),
    )


class LearnerCanChangeBooking(GroupModelPermission):
    group_required = "Learners"
    permission_required = "bookings.change_booking"


class MentorCanChangeBooking(GroupModelPermission):
    group_required = "Mentors"
    permission_required = "bookings.change_booking"