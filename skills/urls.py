from django.urls import path

from .views import (
    SkillCategoryListView,
    SkillListView,
    SkillOfferingDetailView,
    SkillOfferingListCreateView,
)


urlpatterns = [
    path("categories/", SkillCategoryListView.as_view(), name="category-list"),
    path("skills/", SkillListView.as_view(), name="skill-list"),
    path("offerings/", SkillOfferingListCreateView.as_view(), name="offering-list"),
    path(
        "offerings/<int:pk>/",
        SkillOfferingDetailView.as_view(),
        name="offering-detail",
    ),
]