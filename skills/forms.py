from django import forms
from accounts.forms import style_form_fields
from .models import Skill, SkillCategory, SkillOffering


class SkillCategoryForm(forms.ModelForm):
    class Meta:
        model = SkillCategory
        fields = ("name", "description")
        labels = {"name": "Category name", "description": "About this category"}
        help_texts = {
            "name": "Choose a clear name learners can browse.",
            "description": "Optional details about the skills in this category.",
        }
        error_messages = {"name": {"required": "Please enter a category name."}}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_form_fields(self, {"name": "For example, Technology", "description": "Describe the category"})


class SkillForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ("name", "category", "description")
        labels = {"name": "Skill name", "category": "Category", "description": "Skill description"}
        help_texts = {
            "name": "Use the name learners and mentors will search for.",
            "category": "Choose the closest matching category.",
            "description": "Optional information about what this skill covers.",
        }
        error_messages = {"name": {"required": "Please enter a skill name."}}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = SkillCategory.objects.order_by("name")
        style_form_fields(self, {"name": "For example, Python", "description": "Describe the skill"})


class SkillOfferingForm(forms.ModelForm):
    mentor_display = forms.CharField(
        label="Mentor",
        required=False,
        disabled=True,
        help_text="Offerings are always published under your account.",
    )

    class Meta:
        model = SkillOffering
        fields = ("skill", "description", "hourly_rate", "is_active")
        labels = {
            "skill": "Skill you mentor",
            "description": "What learners can expect",
            "hourly_rate": "Hourly rate",
            "is_active": "Available for new bookings",
        }
        help_texts = {
            "skill": "You can create one offering per skill.",
            "description": "Explain your experience and how you structure a session.",
            "hourly_rate": "Enter a non-negative amount in your local currency.",
            "is_active": "Turn this off to hide the offering from new learners.",
        }
        error_messages = {
            "skill": {"required": "Choose a skill for this offering."},
            "hourly_rate": {"invalid": "Enter a valid hourly rate."},
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "hourly_rate": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["mentor_display"].initial = user.get_full_name() or user.username
        self.fields["skill"].queryset = Skill.objects.select_related("category").order_by("name")
        style_form_fields(self, {"description": "Describe your mentoring sessions", "hourly_rate": "25.00"})

    def clean_skill(self):
        skill = self.cleaned_data["skill"]
        if self.user is not None:
            existing = SkillOffering.objects.filter(mentor=self.user, skill=skill)
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise forms.ValidationError("You already have an offering for this skill.")
        return skill
