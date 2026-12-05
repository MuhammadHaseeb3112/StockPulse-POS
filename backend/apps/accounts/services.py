"""
User and staff business actions.

Rules (docs/BUSINESS_RULES.md §1):
- Owner creates and manages managers and cashiers (never another owner).
- Manager creates and manages cashiers only, and only in the manager's own branches.
- Users are never deleted; they are deactivated.
- New staff and reset passwords get a temporary password that must be changed on first login.
"""

import secrets

from django.conf import settings
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import BusinessError
from apps.core.roles import Role
from apps.core.tenancy import allowed_branches
from apps.tenants.models import Branch

from .models import User, UserBranch

# No 0/o/1/l/i so a password read over the phone is not mistaken.
_LETTERS = "abcdefghjkmnpqrstuvwxyz"
_DIGITS = "23456789"


def generate_temporary_password() -> str:
    """Easy to read and type, e.g. "kmrt-4829-wqpz"."""

    def part(chars, n):
        return "".join(secrets.choice(chars) for _ in range(n))

    return f"{part(_LETTERS, 4)}-{part(_DIGITS, 4)}-{part(_LETTERS, 4)}"


def end_all_sessions(user: User) -> None:
    """Every login token issued before now stops working (checked in authentication)."""
    user.tokens_valid_after = timezone.now()
    user.save(update_fields=["tokens_valid_after"])


def tokens_for(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


# ------------------------------------------------------------------ permissions


def _forbidden(message: str, code: str = "permission_denied") -> BusinessError:
    return BusinessError(message, code, status_code=status.HTTP_403_FORBIDDEN)


def manageable_users(actor: User):
    """Users the actor may see in staff management."""
    qs = User.objects.filter(store_id=actor.store_id)
    if actor.role == Role.OWNER:
        return qs
    if actor.role == Role.MANAGER:
        branch_ids = allowed_branches(actor).values_list("id", flat=True)
        cashiers = qs.filter(role=Role.CASHIER, branch_links__branch_id__in=branch_ids)
        return (cashiers | qs.filter(pk=actor.pk)).distinct()
    return qs.filter(pk=actor.pk)


def _check_can_manage(actor: User, target: User) -> None:
    """Raise unless the actor may change the target user."""
    if target.store_id != actor.store_id:
        raise BusinessError("User not found.", "not_found", status_code=status.HTTP_404_NOT_FOUND)
    if actor.pk == target.pk:
        return  # self: limited fields, checked by the caller
    if actor.role == Role.OWNER:
        if target.role == Role.OWNER:
            raise _forbidden("The owner account cannot be changed here.")
        return
    if actor.role == Role.MANAGER and target.role == Role.CASHIER:
        actor_branches = set(allowed_branches(actor).values_list("id", flat=True))
        target_branches = set(target.branch_links.values_list("branch_id", flat=True))
        if target_branches and target_branches <= actor_branches:
            return
    raise _forbidden("You cannot manage this user.")


def _validate_role(actor: User, role: str) -> None:
    if role not in (Role.MANAGER, Role.CASHIER):
        raise BusinessError(
            "Role must be manager or cashier.", "role_not_allowed", fields={"role": ["Invalid."]}
        )
    if actor.role == Role.MANAGER and role != Role.CASHIER:
        raise _forbidden("A manager can create cashiers only.", "role_not_allowed")


def _resolve_branches(actor: User, branch_ids) -> list[Branch]:
    ids = list(dict.fromkeys(int(b) for b in branch_ids or []))
    if not ids:
        raise BusinessError(
            "Choose at least one branch.", "branches_required", fields={"branches": ["Required."]}
        )
    branches = list(allowed_branches(actor).filter(pk__in=ids))
    if len(branches) != len(ids):
        raise BusinessError(
            "One or more branches are not allowed.",
            "branch_not_allowed",
            fields={"branches": ["Not allowed."]},
        )
    return branches


def _resolve_default_branch(branches: list[Branch], default_branch_id) -> Branch:
    if default_branch_id is None:
        return branches[0]
    for branch in branches:
        if branch.pk == int(default_branch_id):
            return branch
    raise BusinessError(
        "Default branch must be one of the chosen branches.",
        "invalid_default_branch",
        fields={"default_branch": ["Must be one of the chosen branches."]},
    )


def check_username_available(username: str, exclude_pk=None) -> str:
    username = (username or "").strip()
    if not username:
        raise BusinessError("Username is required.", "username_required", fields={"username": ["Required."]})
    qs = User.objects.filter(username__iexact=username)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise BusinessError(
            "This username is already taken. Try adding the shop name, e.g. faran.ali.",
            "username_taken",
            fields={"username": ["Already taken."]},
        )
    return username


def _set_branches(user: User, branches: list[Branch]) -> None:
    keep = {b.pk for b in branches}
    UserBranch.objects.filter(user=user).exclude(branch_id__in=keep).delete()
    existing = set(UserBranch.objects.filter(user=user).values_list("branch_id", flat=True))
    UserBranch.objects.bulk_create(
        [UserBranch(user=user, branch=b) for b in branches if b.pk not in existing]
    )


# ---------------------------------------------------------------------- actions


@transaction.atomic
def create_staff(
    *,
    actor: User,
    username: str,
    role: str,
    branch_ids,
    first_name: str = "",
    last_name: str = "",
    phone: str = "",
    default_branch_id=None,
) -> tuple[User, str]:
    """Create a manager or cashier with a temporary password. Returns (user, temporary_password)."""
    _validate_role(actor, role)
    username = check_username_available(username)
    branches = _resolve_branches(actor, branch_ids)
    default_branch = _resolve_default_branch(branches, default_branch_id)

    password = generate_temporary_password()
    user = User.objects.create_user(
        username=username,
        password=password,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        phone=phone.strip(),
        store_id=actor.store_id,
        role=role,
        default_branch=default_branch,
        must_change_password=True,
    )
    _set_branches(user, branches)
    return user, password


_UNSET = object()


@transaction.atomic
def update_staff(
    *,
    actor: User,
    user: User,
    first_name=_UNSET,
    last_name=_UNSET,
    phone=_UNSET,
    role=_UNSET,
    branch_ids=_UNSET,
    default_branch_id=_UNSET,
    is_active=_UNSET,
) -> User:
    _check_can_manage(actor, user)
    is_self = actor.pk == user.pk

    if is_self and any(v is not _UNSET for v in (role, branch_ids, is_active)):
        raise _forbidden("You cannot change your own role, branches or status.", "cannot_change_self")

    if role is not _UNSET and role != user.role:
        if actor.role != Role.OWNER:
            raise _forbidden("Only the owner can change roles.", "role_not_allowed")
        _validate_role(actor, role)
        user.role = role

    if first_name is not _UNSET:
        user.first_name = first_name.strip()
    if last_name is not _UNSET:
        user.last_name = last_name.strip()
    if phone is not _UNSET:
        user.phone = phone.strip()

    if branch_ids is not _UNSET:
        branches = _resolve_branches(actor, branch_ids)
        _set_branches(user, branches)
        current_default = default_branch_id if default_branch_id is not _UNSET else user.default_branch_id
        if current_default not in {b.pk for b in branches}:
            current_default = None
        user.default_branch = _resolve_default_branch(branches, current_default)
    elif default_branch_id is not _UNSET:
        if is_self and user.role == Role.OWNER:
            branches = list(allowed_branches(user))
        else:
            branches = list(Branch.objects.filter(user_links__user=user))
        user.default_branch = _resolve_default_branch(branches, default_branch_id)

    if is_active is not _UNSET and bool(is_active) != user.is_active:
        user.is_active = bool(is_active)
        if not user.is_active:
            user.tokens_valid_after = timezone.now()

    user.save()
    return user


@transaction.atomic
def _no_password_change_in_demo() -> None:
    if settings.DEMO_MODE:
        raise _forbidden("Passwords cannot be changed in the demo.", "demo_mode")


def reset_password(*, actor: User, user: User) -> str:
    """Give the user a new temporary password and log them out everywhere."""
    _no_password_change_in_demo()
    _check_can_manage(actor, user)
    if actor.pk == user.pk:
        raise _forbidden("Use Change password for your own account.", "cannot_change_self")
    password = generate_temporary_password()
    user.set_password(password)
    user.must_change_password = True
    user.tokens_valid_after = timezone.now()
    user.save()
    return password


@transaction.atomic
def change_password(*, user: User, old_password: str, new_password: str) -> dict:
    """User changes own password. Other sessions end; returns fresh tokens for this one."""
    _no_password_change_in_demo()
    if not user.check_password(old_password or ""):
        raise BusinessError(
            "Current password is wrong.", "wrong_password", fields={"old_password": ["Wrong password."]}
        )
    if old_password == new_password:
        raise BusinessError(
            "New password must be different.",
            "same_password",
            fields={"new_password": ["Must be different."]},
        )
    try:
        password_validation.validate_password(new_password, user=user)
    except ValidationError as exc:
        raise BusinessError(
            " ".join(exc.messages), "weak_password", fields={"new_password": list(exc.messages)}
        ) from exc
    user.set_password(new_password)
    user.must_change_password = False
    user.save()
    end_all_sessions(user)
    return tokens_for(user)
