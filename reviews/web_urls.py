from django.urls import path

from .web_views import (
    ReviewCreateView,
    ReviewDeleteView,
    ReviewDetailView,
    ReviewListView,
    ReviewUpdateView,
)


urlpatterns = [
    path("reviews/", ReviewListView.as_view(), name="web-review-list"),
    path("reviews/new/", ReviewCreateView.as_view(), name="web-review-create"),
    path("reviews/<int:pk>/edit/", ReviewUpdateView.as_view(), name="web-review-edit"),
    path("reviews/<int:pk>/delete/", ReviewDeleteView.as_view(), name="web-review-delete"),
    path("reviews/<int:pk>/", ReviewDetailView.as_view(), name="web-review-detail"),
]