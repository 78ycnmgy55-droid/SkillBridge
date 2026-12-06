from django.contrib import admin

from .models import Skill, SkillCategory, SkillOffering


@admin.register(SkillCategory)
class SkillCategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category")
    list_filter = ("category",)
    search_fields = ("name", "description")


@admin.register(SkillOffering)
class SkillOfferingAdmin(admin.ModelAdmin):
    list_display = ("mentor", "skill", "hourly_rate", "is_active", "created_at")
    list_filter = ("is_active", "skill__category")
    search_fields = ("mentor__username", "skill__name", "description")
