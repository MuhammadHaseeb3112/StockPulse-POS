"""
JWT authentication with StockPulse rules:
- the user must belong to a store, and the store must be active (unpaid store = blocked at once);
- tokens issued before `tokens_valid_after` (password change/reset, deactivation) are refused;
- while `must_change_password` is on, only /auth/me/, /auth/change-password/ and /auth/logout/ work.
"""

from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication

PASSWORD_CHANGE_ALLOWED = {"auth-me", "auth-change-password", "auth-logout"}


def check_user_can_use_app(user) -> None:
    """Raise AuthenticationFailed when the user may not use the StockPulse app."""
    if not user.is_active:
        raise exceptions.AuthenticationFailed("This account is turned off.", code="user_inactive")
    if not user.store_id:
        raise exceptions.AuthenticationFailed(
            "This account is not linked to a store and cannot use the app.", code="no_store"
        )
    if not user.store.is_active:
        raise exceptions.AuthenticationFailed(
            "This store is not active. Please contact StockPulse support.", code="store_inactive"
        )


def check_token_still_valid(user, issued_at) -> None:
    if (
        user.tokens_valid_after
        and issued_at is not None
        and int(issued_at) < int(user.tokens_valid_after.timestamp())
    ):
        raise exceptions.AuthenticationFailed(
            "Your session has ended. Please log in again.", code="session_ended"
        )


class StockPulseJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        check_user_can_use_app(user)
        check_token_still_valid(user, validated_token.get("iat"))
        return user

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        if user.must_change_password:
            match = getattr(request, "resolver_match", None) or getattr(
                getattr(request, "_request", None), "resolver_match", None
            )
            if not match or match.url_name not in PASSWORD_CHANGE_ALLOWED:
                raise exceptions.PermissionDenied(
                    "Please change your password first.", code="password_change_required"
                )
        return user, token
