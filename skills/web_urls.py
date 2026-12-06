from django.urls import path

from .web_views import (
    CategoryListView,
    OfferingCreateView,
    OfferingDeleteView,
    OfferingDetailView,
    OfferingListView,
    OfferingUpdateView,
    SkillCatalogView,
    SkillDetailView,
)


urlpatterns = [
    path("categories/", CategoryListView.as_view(), name="web-category-list"),
    path("skills/", SkillCatalogView.as_view(), name="web-skill-list"),
    path("skills/<int:pk>/", SkillDetailView.as_view(), name="web-skill-detail"),
    path("offerings/", OfferingListView.as_view(), name="web-offering-list"),
    path("offerings/new/", OfferingCreateView.as_view(), name="web-offering-create"),
    path("offerings/<int:pk>/edit/", OfferingUpdateView.as_view(), name="web-offering-edit"),
    path("offerings/<int:pk>/delete/", OfferingDeleteView.as_view(), name="web-offering-delete"),
    path("offerings/<int:pk>/", OfferingDetailView.as_view(), name="web-offering-detail"),
]