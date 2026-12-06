import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

from .validators import validate_profile_image


def profile_image_upload_path(instance, filename):
    uploaded_file = getattr(instance.profile_image, "file", None)
    image = getattr(uploaded_file, "image", None)
    extension = {
        "JPEG": "jpg",
        "PNG": "png",
        "WEBP": "webp",
    }.get(getattr(image, "format", None), "jpg")
    return f"profile_images/{instance.pk or 'new'}/{uuid.uuid4().hex}.{extension}"


class User(AbstractUser):

    interested_skills = models.ManyToManyField(
        "skills.Skill",
        related_name="interested_learners",
        blank=True,
    )
    profile_image = models.ImageField(
        upload_to=profile_image_upload_path,
        blank=True,
        validators=[validate_profile_image],
    )

    class Role(models.TextChoices):
        LEARNER = "LEARNER", "Learner"
        MENTOR = "MENTOR", "Mentor"
        BOTH = "BOTH", "Both"

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.LEARNER
    )

    bio = models.TextField(
        blank=True
    )

    location = models.CharField(
        max_length=100,
        blank=True
    )

    def __str__(self):
        return self.username