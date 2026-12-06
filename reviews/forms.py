from django import forms
from django.db.models import Q

from accounts.forms import style_form_fields
from bookings.models import Booking
from .models import Review


class ReviewForm(forms.ModelForm):
    reviewer_display = forms.CharField(
        label="Reviewing as",
        required=False,
        disabled=True,
        help_text="Your review will be published under your account.",
    )

    class Meta:
        model = Review
        fields = ("booking", "rating", "comment")
        labels = {
            "booking": "Completed session",
            "rating": "Your rating",
            "comment": "Your feedback",
        }
        help_texts = {
            "booking": "Only completed sessions that you booked are available.",
            "rating": "Choose a rating from 1 to 5.",
            "comment": "Share constructive feedback about the session.",
        }
        error_messages = {
            "booking": {"required": "Choose the completed session you want to review."},
            "rating": {"required": "Please select a rating from 1 to 5."},
        }
        widgets = {"comment": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if user is not None:
            bookings = Booking.objects.filter(learner=user, status=Booking.Status.COMPLETED)
            if self.instance.pk:
                bookings = bookings.filter(Q(review__isnull=True) | Q(pk=self.instance.booking_id))
            else:
                bookings = bookings.filter(review__isnull=True)
            self.fields["booking"].queryset = bookings.select_related(
                "offering__skill", "offering__mentor"
            ).order_by("-start_time")
            self.fields["reviewer_display"].initial = user.get_full_name() or user.username
        style_form_fields(self, {"comment": "What went well, and what could be improved?"})
