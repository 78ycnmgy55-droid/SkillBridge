from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.permissions import (
    AnyGroupPermissionRequiredMixin,
    GroupPermissionRequiredMixin,
    user_has_group_permission,
)
from notifications.services import schedule_booking_notification
from .forms import BookingForm, BookingUpdateForm
from .models import Booking
from .services import BOOKING_TRANSITIONS, InvalidBookingTransition, transition_booking


class LearnerRequiredMixin(LoginRequiredMixin, GroupPermissionRequiredMixin):
    group_required = "Learners"


class BookingParticipantPermissionMixin(LoginRequiredMixin, AnyGroupPermissionRequiredMixin):
    group_permissions = (
        ("Learners", "bookings.view_booking"),
        ("Mentors", "bookings.view_booking"),
    )


class BookingListView(BookingParticipantPermissionMixin, ListView):
    template_name = "bookings/booking_list.html"
    context_object_name = "bookings"
    paginate_by = 15

    def get_queryset(self):
        return Booking.objects.filter(
            Q(learner=self.request.user) | Q(offering__mentor=self.request.user)
        ).select_related("learner", "offering__mentor", "offering__skill").order_by("-created_at")


class BookingDetailView(BookingParticipantPermissionMixin, DetailView):
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"

    def get_queryset(self):
        return Booking.objects.filter(
            Q(learner=self.request.user) | Q(offering__mentor=self.request.user)
        ).select_related("learner", "offering__mentor", "offering__skill")


class BookingCreateView(LearnerRequiredMixin, CreateView):
    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"
    permission_required = "bookings.add_booking"

    def get_initial(self):
        initial = super().get_initial()
        offering = self.get_offering()
        if offering:
            initial["offering"] = offering.pk
        return initial

    def get_offering(self):
        if not hasattr(self, "_offering"):
            from skills.models import SkillOffering

            self._offering = get_object_or_404(
                SkillOffering.objects.filter(is_active=True),
                pk=self.kwargs["offering_id"],
            )
            if self._offering.mentor_id == self.request.user.pk:
                raise Http404
        return self._offering

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        kwargs["initial_offering"] = self.get_offering()
        return kwargs

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save(commit=False)
            self.object.learner = self.request.user
            self.object.status = Booking.Status.PENDING
            self.object.save()
            schedule_booking_notification(self.object)
        messages.success(self.request, "Your booking request has been sent to the mentor.")
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse("booking-detail", kwargs={"pk": self.object.pk})


class BookingUpdateView(LearnerRequiredMixin, UpdateView):
    form_class = BookingUpdateForm
    template_name = "bookings/booking_form.html"
    permission_required = "bookings.change_booking"

    def get_queryset(self):
        return Booking.objects.filter(learner=self.request.user, status=Booking.Status.PENDING).select_related(
            "learner", "offering__mentor", "offering__skill"
        )

    def form_valid(self, form):
        messages.success(self.request, "Your pending booking request has been updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("booking-detail", kwargs={"pk": self.object.pk})


class BookingDeleteView(LearnerRequiredMixin, DeleteView):
    template_name = "bookings/booking_confirm_delete.html"
    success_url = reverse_lazy("web-booking-list")
    permission_required = "bookings.delete_booking"

    def get_queryset(self):
        return Booking.objects.filter(
            learner=self.request.user,
            status__in=(Booking.Status.PENDING, Booking.Status.CANCELLED),
        ).select_related("offering__skill")

    def form_valid(self, form):
        messages.success(self.request, "The booking request has been deleted.")
        return super().form_valid(form)


class BookingActionView(LoginRequiredMixin, View):
    def post(self, request, pk, action):
        if action not in BOOKING_TRANSITIONS:
            raise Http404
        transition = BOOKING_TRANSITIONS[action]
        actor = transition["actor"]
        group_name = "Mentors" if actor == "mentor" else "Learners"
        if not user_has_group_permission(
            request.user,
            group_name,
            "bookings.change_booking",
        ):
            raise PermissionDenied

        queryset = Booking.objects.select_for_update(of=("self",)).select_related(
            "learner", "offering__mentor", "offering__skill"
        )
        if actor == "mentor":
            queryset = queryset.filter(offering__mentor=request.user)
        else:
            queryset = queryset.filter(learner=request.user)

        with transaction.atomic():
            booking = get_object_or_404(queryset, pk=pk)
            try:
                transition_booking(booking, action)
            except InvalidBookingTransition as exc:
                messages.error(request, str(exc))
                return redirect("booking-detail", pk=booking.pk)

        messages.success(request, transition["success_message"])
        return redirect("booking-detail", pk=booking.pk)