from rest_framework import serializers

from bookings.models import Booking
from skills.serializers import PublicUserSerializer
from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    booking = serializers.IntegerField(source="booking_id", read_only=True)
    booking_id = serializers.PrimaryKeyRelatedField(
        source="booking",
        queryset=Booking.objects.select_related("offering__mentor"),
        write_only=True,
    )
    reviewer = PublicUserSerializer(read_only=True)

    class Meta:
        model = Review
        fields = (
            "id",
            "booking",
            "booking_id",
            "reviewer",
            "rating",
            "comment",
            "created_at",
        )
        read_only_fields = ("id", "booking", "reviewer", "created_at")

    def validate(self, attrs):
        booking = attrs.get("booking")
        request = self.context.get("request")
        if booking and request:
            if booking.offering.mentor_id == request.user.pk:
                raise serializers.ValidationError({
                    "booking_id": "You cannot review your own mentoring session."
                })
            if booking.learner_id != request.user.pk:
                raise serializers.ValidationError({
                    "booking_id": "Only the learner who booked this session can review it."
                })
            if booking.status != Booking.Status.COMPLETED:
                raise serializers.ValidationError({
                    "booking_id": "Only completed sessions can be reviewed."
                })
            if Review.objects.filter(booking=booking).exists():
                raise serializers.ValidationError({
                    "booking_id": "This session already has a review."
                })
        return attrs

    def create(self, validated_data):
        return Review.objects.create(
            reviewer=self.context["request"].user,
            **validated_data,
        )