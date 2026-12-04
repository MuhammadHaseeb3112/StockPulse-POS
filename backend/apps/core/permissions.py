"""
Role permissions for API views. Services check limits again (golden rule: never trust only the view).
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .roles import Role, role_at_least


def is_store_member(user) -> bool:
    """Logged-in user that belongs to an active store. Super Admin (no store) is not a member."""
    if not (user and user.is_authenticated and user.is_active):
        return False
    store = getattr(user, "store", None)
    return store is not None and store.is_active


class IsStoreMember(BasePermission):
    message = "You must belong to an active store."

    def has_permission(self, request, view):
        return is_store_member(request.user)


class _MinimumRole(IsStoreMember):
    minimum_role: str = Role.CASHIER

    def has_permission(self, request, view):
        return super().has_permission(request, view) and role_at_least(request.user.role, self.minimum_role)


class IsCashier(_MinimumRole):
    """Any store member (cashier, manager or owner)."""

    minimum_role = Role.CASHIER


class IsManager(_MinimumRole):
    message = "Only a manager or the owner can do this."
    minimum_role = Role.MANAGER


class IsOwner(_MinimumRole):
    message = "Only the owner can do this."
    minimum_role = Role.OWNER


class ReadAnyWriteManager(IsStoreMember):
    """Every store member can read; only manager or owner can create, change or delete."""

    message = "Only a manager or the owner can change this."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS:
            return True
        return role_at_least(request.user.role, Role.MANAGER)


class ReadAnyWriteOwner(IsStoreMember):
    """Every store member can read; only the owner can change."""

    message = "Only the owner can change this."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS:
            return True
        return role_at_least(request.user.role, Role.OWNER)
