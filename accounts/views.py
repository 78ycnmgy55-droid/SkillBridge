from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib import messages
from django.db.models import Count, Prefetch, Q
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from bookings.models import Booking
from notifications.models import Notification
from reviews.models import Review
from skills.models import SkillCategory, SkillOffering
from .forms import ProfileForm, RegistrationForm, SiteAuthenticationForm
from .permissions import GroupPermissionRequiredMixin
from .models import User


class HomeView(TemplateView):
    template_name = "accounts/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = SkillCategory.objects.order_by("name")[:6]
        context["offerings"] = SkillOffering.objects.filter(is_active=True).select_related(
            "mentor", "skill", "skill__category"
        ).order_by("-created_at")[:6]
        context["mentor_count"] = User.objects.filter(
            role__in=(User.Role.MENTOR, User.Role.BOTH)
        ).count()
        return context


class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("dashboard")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(self.request, "Welcome to SkillBridge. Your account is ready.")
        return response


class SiteLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = SiteAuthenticationForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return reverse_lazy("dashboard")


class SiteLogoutView(LogoutView):
    next_page = reverse_lazy("home")


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        bookings = Booking.objects.filter(Q(learner=user) | Q(offering__mentor=user))
        context["booking_count"] = bookings.count()
        context["recent_bookings"] = bookings.select_related(
            "learner", "offering__mentor", "offering__skill"
        ).order_by("-created_at")[:5]
        context["active_offerings"] = SkillOffering.objects.filter(
            mentor=user, is_active=True
        ).select_related("skill")[:5]
        context["unread_notifications"] = Notification.objects.filter(
            recipient=user, is_read=False
        ).count()
        return context


class LearnerDashboardView(LoginRequiredMixin, GroupPermissionRequiredMixin, TemplateView):
    template_name = "accounts/learner_dashboard.html"
    group_required = "Learners"
    permission_required = "bookings.view_booking"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["bookings"] = Booking.objects.filter(learner=self.request.user).select_related(
            "offering__mentor", "offering__skill"
        ).order_by("-created_at")
        context["interested_skills"] = self.request.user.interested_skills.order_by("name")
        context["reviews"] = Review.objects.filter(reviewer=self.request.user).select_related(
            "booking__offering__skill"
        ).order_by("-created_at")[:5]
        return context


class MentorDashboardView(LoginRequiredMixin, GroupPermissionRequiredMixin, TemplateView):
    template_name = "accounts/mentor_dashboard.html"
    group_required = "Mentors"
    permission_required = "skills.view_skilloffering"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["offerings"] = SkillOffering.objects.filter(mentor=self.request.user).select_related(
            "skill", "skill__category"
        ).order_by("-created_at")
        context["bookings"] = Booking.objects.filter(
            offering__mentor=self.request.user
        ).select_related("learner", "offering__skill").order_by("-created_at")
        context["reviews"] = Review.objects.filter(
            booking__offering__mentor=self.request.user
        ).select_related("reviewer", "booking__offering__skill").order_by("-created_at")[:5]
        return context


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = "accounts/profile_form.html"
    success_url = reverse_lazy("dashboard")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Your profile has been updated.")
        return super().form_valid(form)


class MentorListView(ListView):
    model = User
    template_name = "accounts/mentor_list.html"
    context_object_name = "mentors"
    paginate_by = 12

    def get_queryset(self):
        return User.objects.filter(role__in=(User.Role.MENTOR, User.Role.BOTH)).annotate(
            offering_count=Count("skill_offerings", filter=Q(skill_offerings__is_active=True))
        ).order_by("username")


class MentorDetailView(DetailView):
    model = User
    template_name = "accounts/mentor_detail.html"
    context_object_name = "mentor"
    slug_field = "username"
    slug_url_kwarg = "username"

    def get_queryset(self):
        return User.objects.filter(role__in=(User.Role.MENTOR, User.Role.BOTH)).prefetch_related(
            Prefetch(
                "skill_offerings",
                queryset=SkillOffering.objects.filter(is_active=True).select_related("skill", "skill__category"),
                to_attr="active_offerings",
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["reviews"] = Review.objects.filter(
            booking__offering__mentor=self.object
        ).select_related("reviewer", "booking__offering__skill").order_by("-created_at")
        return context


def page_not_found(request, exception):
    return render(request, "404.html", status=404)


def server_error(request):
    return render(request, "500.html", status=500)
