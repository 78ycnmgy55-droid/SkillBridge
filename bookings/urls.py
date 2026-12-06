from django.urls import path

from .views import (
    AcceptBookingView,
    BookingListCreateView,
    CancelBookingView,
    CompleteBookingView,
    RejectBookingView,
)


urlpatterns = [
    path("bookings/", BookingListCreateView.as_view(), name="booking-list"),
    path(
        "bookings/<int:pk>/accept/",
        AcceptBookingView.as_view(),
        name="booking-accept",
    ),
    path(
        "bookings/<int:pk>/reject/",
        RejectBookingView.as_view(),
        name="booking-reject",
    ),
    path(
        "bookings/<int:pk>/cancel/",
        CancelBookingView.as_view(),
        name="booking-cancel",
    ),
    path(
        "bookings/<int:pk>/complete/",
        CompleteBookingView.as_view(),
        name="booking-complete",
    ),
]