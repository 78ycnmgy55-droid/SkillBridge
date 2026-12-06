from rest_framework import serializers

from accounts.models import User
from .models import Skill, SkillCategory, SkillOffering


class PublicUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username")


class SkillCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SkillCategory
        fields = ("id", "name", "description")


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ("id", "name", "description", "category")


class SkillOfferingSerializer(serializers.ModelSerializer):
    mentor = PublicUserSerializer(read_only=True)
    skill = SkillSerializer(read_only=True)
    skill_id = serializers.PrimaryKeyRelatedField(
        source="skill",
        queryset=Skill.objects.all(),
        write_only=True,
    )

    class Meta:
        model = SkillOffering
        fields = (
            "id",
            "mentor",
            "skill",
            "skill_id",
            "description",
            "hourly_rate",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "mentor", "created_at")

    def validate(self, attrs):
        request = self.context.get("request")
        skill = attrs.get("skill")
        if request and skill and SkillOffering.objects.filter(
            mentor=request.user,
            skill=skill,
        ).exists():
            raise serializers.ValidationError({
                "skill_id": "You already have an offering for this skill."
            })

        hourly_rate = attrs.get("hourly_rate")
        if hourly_rate is not None and hourly_rate < 0:
            raise serializers.ValidationError({
                "hourly_rate": "Hourly rate cannot be negative."
            })
        return attrs