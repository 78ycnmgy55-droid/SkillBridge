
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("SkillBridge Profile", {
            "fields": ("role", "bio", "location"),
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ("SkillBridge Profile", {
            "fields": ("role", "bio", "location"),
        }),
    )

    list_display = (
        "username",
        "email",
        "role",
        "is_staff",
        "is_active",
    )
    list_filter = ("role", "is_staff", "is_active")
