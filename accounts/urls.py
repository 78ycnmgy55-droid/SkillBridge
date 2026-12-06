from django.urls import path

from .views import (
    DashboardView,
    HomeView,
    LearnerDashboardView,
    MentorDashboardView,
    MentorDetailView,
    MentorListView,
    ProfileUpdateView,
    RegisterView,
    SiteLoginView,
    SiteLogoutView,
)


urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", SiteLoginView.as_view(), name="login"),
    path("logout/", SiteLogoutView.as_view(), name="logout"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("dashboard/learner/", LearnerDashboardView.as_view(), name="learner-dashboard"),
    path("dashboard/mentor/", MentorDashboardView.as_view(), name="mentor-dashboard"),
    path("profile/", ProfileUpdateView.as_view(), name="profile-edit"),
    path("mentors/", MentorListView.as_view(), name="mentor-list"),
    path("mentors/<str:username>/", MentorDetailView.as_view(), name="mentor-detail"),
]