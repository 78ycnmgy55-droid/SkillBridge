from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.permissions import GroupPermissionRequiredMixin
from .forms import SkillOfferingForm
from .models import Skill, SkillCategory, SkillOffering


class MentorRequiredMixin(LoginRequiredMixin, GroupPermissionRequiredMixin):
    group_required = "Mentors"


class SkillCatalogView(ListView):
    model = Skill
    template_name = "skills/skill_list.html"
    context_object_name = "skills"
    paginate_by = 18

    def get_queryset(self):
        return Skill.objects.select_related("category").annotate(
            active_offering_count=Count("offerings", filter=Q(offerings__is_active=True))
        ).order_by("name")


class SkillDetailView(DetailView):
    model = Skill
    template_name = "skills/skill_detail.html"
    context_object_name = "skill"

    def get_queryset(self):
        return Skill.objects.select_related("category")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["offerings"] = SkillOffering.objects.filter(
            skill=self.object, is_active=True
        ).select_related("mentor", "skill__category").order_by("hourly_rate", "mentor__username")
        return context


class CategoryListView(ListView):
    model = SkillCategory
    template_name = "skills/category_list.html"
    context_object_name = "categories"
    paginate_by = 18

    def get_queryset(self):
        return SkillCategory.objects.annotate(skill_count=Count("skills")).order_by("name")


class OfferingListView(ListView):
    model = SkillOffering
    template_name = "skills/offering_list.html"
    context_object_name = "offerings"
    paginate_by = 12

    def get_queryset(self):
        return SkillOffering.objects.filter(is_active=True).select_related(
            "mentor", "skill", "skill__category"
        ).order_by("-created_at")


class OfferingDetailView(DetailView):
    model = SkillOffering
    template_name = "skills/offering_detail.html"
    context_object_name = "offering"

    def get_queryset(self):
        queryset = SkillOffering.objects.select_related("mentor", "skill", "skill__category")
        if self.request.user.is_authenticated:
            return queryset.filter(Q(is_active=True) | Q(mentor=self.request.user))
        return queryset.filter(is_active=True)


class OfferingCreateView(MentorRequiredMixin, CreateView):
    model = SkillOffering
    form_class = SkillOfferingForm
    template_name = "skills/offering_form.html"
    permission_required = "skills.add_skilloffering"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.mentor = self.request.user
        messages.success(self.request, "Your mentoring offering has been created.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("web-offering-detail", kwargs={"pk": self.object.pk})


class OfferingUpdateView(MentorRequiredMixin, UpdateView):
    model = SkillOffering
    form_class = SkillOfferingForm
    template_name = "skills/offering_form.html"
    permission_required = "skills.change_skilloffering"

    def get_queryset(self):
        return SkillOffering.objects.filter(mentor=self.request.user).select_related("skill", "mentor")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, "Your mentoring offering has been updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("web-offering-detail", kwargs={"pk": self.object.pk})


class OfferingDeleteView(MentorRequiredMixin, DeleteView):
    template_name = "skills/offering_confirm_delete.html"
    success_url = reverse_lazy("web-offering-list")
    permission_required = "skills.delete_skilloffering"

    def get_queryset(self):
        return SkillOffering.objects.filter(
            mentor=self.request.user,
            bookings__isnull=True,
        ).select_related("skill")

    def form_valid(self, form):
        messages.success(self.request, "The offering has been deleted.")
        return super().form_valid(form)
