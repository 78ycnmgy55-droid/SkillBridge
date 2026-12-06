from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from skills.models import SkillOffering
from skills.serializers import PublicUserSerializer, SkillOfferingSerializer
from .models import Booking


class BookingSerializer(serializers.ModelSerializer):
    learner = PublicUserSerializer(read_only=True)
    offering = SkillOfferingSerializer(read_only=True)
    offering_id = serializers.PrimaryKeyRelatedField(
        source="offering",
        queryset=SkillOffering.objects.filter(is_active=True),
        write_only=True,
    )

    class Meta:
        model = Booking
        fields = (
            "id",
            "learner",
            "offering",
            "offering_id",
            "start_time",
            "end_time",
            "status",
            "message",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "learner", "status", "created_at", "updated_at")

    def validate(self, attrs):
        start_time = attrs.get("start_time")
        end_time = attrs.get("end_time")
        if start_time and end_time and end_time <= start_time:
            raise serializers.ValidationError({
                "end_time": "End time must be later than start time."
            })

        offering = attrs.get("offering")
        request = self.context.get("request")
        if offering and request and offering.mentor_id == request.user.pk:
            raise serializers.ValidationError({
                "offering_id": "You cannot book your own offering."
            })
        return attrs

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise serializers.ValidationError(detail) from exc