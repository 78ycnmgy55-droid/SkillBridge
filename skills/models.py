from django.db import models


class SkillCategory(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Skill(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        SkillCategory,
        on_delete=models.CASCADE,
        related_name="skills",
    )
    mentors = models.ManyToManyField(
        "accounts.User",
        through="skills.SkillOffering",
        related_name="offered_skills",
        blank=True,
    )

    def __str__(self):
        return self.name


class SkillOffering(models.Model):
    mentor = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="skill_offerings",
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="offerings",
    )
    description = models.TextField(blank=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("mentor", "skill"),
                name="unique_mentor_skill_offering",
            ),
            models.CheckConstraint(
                condition=models.Q(hourly_rate__gte=0),
                name="skill_offering_rate_nonnegative",
            ),
        ]

    def __str__(self):
        return f"{self.skill} offered by {self.mentor}"
