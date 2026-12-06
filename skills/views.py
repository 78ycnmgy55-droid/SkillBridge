from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Skill, SkillCategory, SkillOffering
from .permissions import IsMentor
from .serializers import (
    SkillCategorySerializer,
    SkillOfferingSerializer,
    SkillSerializer,
)


class SkillCategoryListView(generics.ListAPIView):
    queryset = SkillCategory.objects.all().order_by("name")
    serializer_class = SkillCategorySerializer
    permission_classes = (AllowAny,)


class SkillListView(generics.ListAPIView):
    queryset = Skill.objects.select_related("category").all().order_by("name")
    serializer_class = SkillSerializer
    permission_classes = (AllowAny,)


class SkillOfferingListCreateView(generics.ListCreateAPIView):
    serializer_class = SkillOfferingSerializer

    def get_queryset(self):
        return SkillOffering.objects.filter(is_active=True).select_related(
            "mentor",
            "skill__category",
        ).order_by("-created_at")

    def get_permissions(self):
        if self.request.method == "POST":
            return (IsMentor(),)
        return (AllowAny(),)

    def perform_create(self, serializer):
        serializer.save(mentor=self.request.user)


class SkillOfferingDetailView(generics.RetrieveAPIView):
    queryset = SkillOffering.objects.filter(is_active=True).select_related(
        "mentor",
        "skill__category",
    )
    serializer_class = SkillOfferingSerializer
    permission_classes = (AllowAny,)
