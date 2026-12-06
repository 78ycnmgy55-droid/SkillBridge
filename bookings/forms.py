from django import forms

from accounts.forms import style_form_fields
from skills.models import SkillOffering
from .models import Booking


class BookingForm(forms.ModelForm):
    learner_display = forms.CharField(
        label="Booking as",
        required=False,
        disabled=True,
        help_text="The booking will be associated with your account.",
    )

    class Meta:
        model = Booking
        fields = ("offering", "start_time", "end_time", "message")
        labels = {
            "offering": "Mentoring offering",
            "start_time": "Session starts",
            "end_time": "Session ends",
            "message": "Message to the mentor",
        }
        help_texts = {
            "offering": "Select the active offering you want to book.",
            "start_time": "Choose the date and local time you would like to meet.",
            "end_time": "The session must end after it starts.",
            "message": "Share your goals or any details the mentor should know.",
        }
        error_messages = {
            "offering": {"required": "Choose an offering before requesting a session."},
            "start_time": {"required": "Choose when your session should start."},
            "end_time": {"required": "Choose when your session should end."},
        }
        widgets = {
            "start_time": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
            "end_time": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
            "message": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, user=None, initial_offering=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        offerings = SkillOffering.objects.filter(is_active=True).select_related(
            "mentor", "skill"
        ).order_by("skill__name")
        if user is not None:
            offerings = offerings.exclude(mentor=user)
            self.fields["learner_display"].initial = user.get_full_name() or user.username
        self.fields["offering"].queryset = offerings
        if initial_offering is not None:
            self.initial.setdefault("offering", initial_offering.pk)
        style_form_fields(self, {"message": "Tell the mentor what you would like to learn"})

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        if start_time and end_time and end_time <= start_time:
            self.add_error("end_time", "The session end must be later than its start.")
        return cleaned_data


class BookingUpdateForm(forms.ModelForm):
    learner_display = forms.CharField(
        label="Learner",
        required=False,
        disabled=True,
        help_text="Only the learner who created this request can update it.",
    )
    offering_display = forms.CharField(
        label="Offering",
        required=False,
        disabled=True,
        help_text="The selected mentor and offering cannot be changed after requesting.",
    )

    class Meta:
        model = Booking
        fields = ("start_time", "end_time", "message")
        labels = {
            "start_time": "Session starts",
            "end_time": "Session ends",
            "message": "Message to the mentor",
        }
        help_texts = {
            "start_time": "Choose the requested date and time.",
            "end_time": "The session must end after it starts.",
            "message": "Update your note to the mentor.",
        }
        widgets = {
            "start_time": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "end_time": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "message": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["learner_display"].initial = self.instance.learner.get_full_name() or self.instance.learner.username
        self.fields["offering_display"].initial = str(self.instance.offering)
        style_form_fields(self, {"message": "Add any updated details for the mentor"})

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        if start_time and end_time and end_time <= start_time:
            self.add_error("end_time", "The session end must be later than its start.")
        return cleaned_data
