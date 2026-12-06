from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from skills.models import Skill
from .models import User
from .validators import MAX_PROFILE_IMAGE_SIZE_BYTES, validate_profile_image


def style_form_fields(form, placeholders=None):
    placeholders = placeholders or {}
    for name, field in form.fields.items():
        widget = field.widget
        if isinstance(widget, forms.CheckboxInput):
            css_class = "form-check-input"
        elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
            css_class = "form-select"
        else:
            css_class = "form-control"
        widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css_class}".strip()
        if not isinstance(widget, (forms.CheckboxInput, forms.Select, forms.SelectMultiple)):
            widget.attrs.setdefault("placeholder", placeholders.get(name, field.label))


class RegistrationForm(UserCreationForm):
    error_messages = {
        **UserCreationForm.error_messages,
        "password_mismatch": "The passwords do not match. Please try again.",
    }
    interested_skills = forms.ModelMultipleChoiceField(
        queryset=Skill.objects.order_by("name"),
        required=False,
        label="Skills you want to learn",
        help_text="Choose any skills you are interested in learning.",
        widget=forms.SelectMultiple,
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "bio",
            "location",
            "interested_skills",
        )
        labels = {
            "username": "Username",
            "email": "Email address",
            "first_name": "First name",
            "last_name": "Last name",
            "role": "I want to join as",
            "bio": "About me",
            "location": "Location",
        }
        help_texts = {
            "username": "Use a name you will recognize when booking sessions.",
            "role": "Choose Learner, Mentor, or Both.",
            "bio": "A short introduction helps the community get to know you.",
            "location": "City or region; this field is optional.",
        }
        error_messages = {
            "username": {"unique": "That username is already taken. Please choose another."},
            "email": {"invalid": "Enter a valid email address."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "Password"
        self.fields["password1"].help_text = "Use a strong password that you do not use elsewhere."
        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].help_text = "Enter the same password again to confirm it."
        style_form_fields(self, {
            "username": "Choose a username",
            "email": "you@example.com",
            "first_name": "First name",
            "last_name": "Last name",
            "bio": "Tell the community a little about yourself",
            "location": "City or region",
            "password1": "Create a password",
            "password2": "Repeat your password",
        })


class SiteAuthenticationForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "The username or password was not recognized. Please try again.",
        "inactive": "This account is inactive. Please contact support.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Username"
        self.fields["password"].label = "Password"
        self.fields["username"].help_text = "Enter the username you registered with."
        style_form_fields(self, {"username": "Your username", "password": "Your password"})


class ProfileForm(forms.ModelForm):
    username = forms.CharField(
        label="Username",
        disabled=True,
        help_text="Your username cannot be changed here.",
    )
    profile_image = forms.ImageField(
        required=False,
        label="Profile image",
        help_text="Upload a PNG, JPEG, or WebP image up to 5 MB.",
        error_messages={
            "invalid_image": "Please upload a valid PNG, JPEG, or WebP image.",
        },
        widget=forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg,image/webp"}),
    )

    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "bio",
            "location",
            "interested_skills",
            "profile_image",
        )
        labels = {
            "first_name": "First name",
            "last_name": "Last name",
            "email": "Email address",
            "bio": "About me",
            "location": "Location",
            "interested_skills": "Skills I want to learn",
        }
        help_texts = {
            "email": "Used only for account-related communication.",
            "bio": "Share a short introduction with other members.",
            "location": "City or region; optional.",
            "interested_skills": "Select the skills you are interested in learning.",
        }
        widgets = {"bio": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["interested_skills"].queryset = Skill.objects.order_by("name")
        self.fields["interested_skills"].widget.attrs["size"] = 6
        style_form_fields(self, {"email": "you@example.com", "bio": "A little about you", "location": "City or region"})

    def clean_profile_image(self):
        image = self.cleaned_data.get("profile_image")
        if image:
            if image.size > MAX_PROFILE_IMAGE_SIZE_BYTES:
                raise forms.ValidationError("Profile images must be 5 MB or smaller.")
            validate_profile_image(image)
        return image
