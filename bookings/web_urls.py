from django.urls import path

from .web_views import (
    BookingActionView,
    BookingCreateView,
    BookingDeleteView,
    BookingDetailView,
    BookingListView,
    BookingUpdateView,
)


urlpatterns = [
    path("bookings/", BookingListView.as_view(), name="web-booking-list"),
    path("bookings/new/<int:offering_id>/", BookingCreateView.as_view(), name="booking-create"),
    path("bookings/<int:pk>/edit/", BookingUpdateView.as_view(), name="booking-edit"),
    path("bookings/<int:pk>/delete/", BookingDeleteView.as_view(), name="booking-delete"),
    path("bookings/<int:pk>/action/<str:action>/", BookingActionView.as_view(), name="booking-action"),
    path("bookings/<int:pk>/", BookingDetailView.as_view(), name="booking-detail"),
]