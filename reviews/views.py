from django.db.models import Q
from rest_framework import generics

from accounts.permissions import AnyGroupModelPermission, GroupModelPermission
from .models import Review
from .serializers import ReviewSerializer


class CanCreateReview(GroupModelPermission):
    group_required = "Learners"
    permission_required = "reviews.add_review"


class CanViewReviews(AnyGroupModelPermission):
    group_permissions = (
        ("Learners", "reviews.view_review"),
        ("Mentors", "reviews.view_review"),
    )


class ReviewListCreateView(generics.ListCreateAPIView):
    serializer_class = ReviewSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return (CanCreateReview(),)
        return (CanViewReviews(),)

    def get_queryset(self):
        user = self.request.user
        return Review.objects.filter(
            Q(booking__learner=user) | Q(booking__offering__mentor=user)
        ).select_related("reviewer", "booking__learner", "booking__offering__mentor")
