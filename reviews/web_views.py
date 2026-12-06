from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.permissions import (
    AnyGroupPermissionRequiredMixin,
    GroupPermissionRequiredMixin,
)
from .forms import ReviewForm
from .models import Review


class ReviewViewerPermissionMixin(LoginRequiredMixin, AnyGroupPermissionRequiredMixin):
    group_permissions = (
        ("Learners", "reviews.view_review"),
        ("Mentors", "reviews.view_review"),
    )


class LearnerReviewPermissionMixin(LoginRequiredMixin, GroupPermissionRequiredMixin):
    group_required = "Learners"


class ReviewListView(ReviewViewerPermissionMixin, ListView):
    template_name = "reviews/review_list.html"
    context_object_name = "reviews"
    paginate_by = 15

    def get_queryset(self):
        user = self.request.user
        return Review.objects.filter(
            Q(reviewer=user) | Q(booking__offering__mentor=user)
        ).select_related("reviewer", "booking__learner", "booking__offering__mentor", "booking__offering__skill").order_by("-created_at")


class ReviewDetailView(ReviewViewerPermissionMixin, DetailView):
    template_name = "reviews/review_detail.html"
    context_object_name = "review"

    def get_queryset(self):
        user = self.request.user
        return Review.objects.filter(
            Q(reviewer=user) | Q(booking__offering__mentor=user)
        ).select_related("reviewer", "booking__learner", "booking__offering__mentor", "booking__offering__skill")


class ReviewCreateView(LearnerReviewPermissionMixin, CreateView):
    form_class = ReviewForm
    template_name = "reviews/review_form.html"
    success_url = reverse_lazy("web-review-list")
    permission_required = "reviews.add_review"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        booking_id = self.request.GET.get("booking")
        if booking_id:
            initial["booking"] = booking_id
        return initial

    def form_valid(self, form):
        form.instance.reviewer = self.request.user
        messages.success(self.request, "Thank you for sharing your feedback.")
        return super().form_valid(form)


class ReviewUpdateView(LearnerReviewPermissionMixin, UpdateView):
    form_class = ReviewForm
    template_name = "reviews/review_form.html"
    permission_required = "reviews.change_review"

    def get_queryset(self):
        return Review.objects.filter(reviewer=self.request.user).select_related("booking")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, "Your review has been updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("web-review-detail", kwargs={"pk": self.object.pk})


class ReviewDeleteView(LearnerReviewPermissionMixin, DeleteView):
    template_name = "reviews/review_confirm_delete.html"
    success_url = reverse_lazy("web-review-list")
    permission_required = "reviews.delete_review"

    def get_queryset(self):
        return Review.objects.filter(reviewer=self.request.user).select_related("booking__offering__skill")

    def form_valid(self, form):
        messages.success(self.request, "Your review has been deleted.")
        return super().form_valid(form)
