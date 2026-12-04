from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import ChangePasswordView, LoginView, LogoutView, MeView, RefreshView, StaffViewSet

router = SimpleRouter()
router.register("users", StaffViewSet, basename="staff")

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    *router.urls,
]
