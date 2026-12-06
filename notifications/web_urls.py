from django.urls import path

from .web_views import NotificationMarkReadPageView, NotificationPageView


urlpatterns = [
    path("notifications/", NotificationPageView.as_view(), name="web-notification-list"),
    path(
        "notifications/<int:pk>/read/",
        NotificationMarkReadPageView.as_view(),
        name="web-notification-mark-read",
    ),
]