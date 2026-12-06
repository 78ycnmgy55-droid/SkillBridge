from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.services import schedule_booking_notification
from .models import Booking
from .permissions import (
    CanViewBookings,
    IsLearner,
    LearnerCanChangeBooking,
    MentorCanChangeBooking,
)
from .serializers import BookingSerializer
from .services import BOOKING_TRANSITIONS, InvalidBookingTransition, transition_booking


class BookingListCreateView(generics.ListCreateAPIView):
    serializer_class = BookingSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return (IsLearner(),)
        return (CanViewBookings(),)

    def get_queryset(self):
        user = self.request.user
        return Booking.objects.filter(
            Q(learner=user) | Q(offering__mentor=user)
        ).select_related(
            "learner",
            "offering__mentor",
            "offering__skill__category",
        ).order_by("-created_at")

    def perform_create(self, serializer):
        with transaction.atomic():
            booking = serializer.save(learner=self.request.user)
            schedule_booking_notification(booking)


class BookingStatusActionView(APIView):
    action = None

    def get_permissions(self):
        actor = BOOKING_TRANSITIONS[self.action]["actor"]
        if actor == "mentor":
            return (MentorCanChangeBooking(),)
        return (LearnerCanChangeBooking(),)

    def post(self, request, pk):
        transition = BOOKING_TRANSITIONS[self.action]
        queryset = Booking.objects.select_for_update(of=("self",)).select_related(
            "learner",
            "offering__mentor",
            "offering__skill__category",
        )
        if transition["actor"] == "mentor":
            queryset = queryset.filter(offering__mentor=request.user)
        else:
            queryset = queryset.filter(learner=request.user)

        with transaction.atomic():
            booking = get_object_or_404(queryset, pk=pk)
            try:
                transition_booking(booking, self.action)
            except InvalidBookingTransition as exc:
                raise serializers.ValidationError({"status": str(exc)}) from exc

        return Response(
            BookingSerializer(booking, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class AcceptBookingView(BookingStatusActionView):
    action = "accept"


class RejectBookingView(BookingStatusActionView):
    action = "reject"


class CancelBookingView(BookingStatusActionView):
    action = "cancel"


class CompleteBookingView(BookingStatusActionView):
    action = "complete"
