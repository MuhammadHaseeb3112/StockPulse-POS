"""
User and UserBranch.

The custom User model must exist from the first migration, so it is created in Phase 0.
Login rules (must change password, inactive store block, staff management) come in Phase 1A.
"""

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.roles import Role, role_at_least


class User(AbstractUser):
    store = models.ForeignKey(
        "tenants.Store",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
        help_text="Empty only for the Super Admin.",
    )
    role = models.CharField(max_length=10, choices=Role.choices, blank=True)
    default_branch = models.ForeignKey(
        "tenants.Branch", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    phone = models.CharField(max_length=30, blank=True)
    must_change_password = models.BooleanField(default=False)
    tokens_valid_after = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        help_text="Login tokens issued before this time stop working (password change/reset, deactivation).",
    )

    def clean(self):
        super().clean()
        if self.store_id and not self.role:
            raise ValidationError({"role": "A store user needs a role."})
        if not self.store_id and self.role:
            raise ValidationError({"store": "A user with a role must belong to a store."})
        if self.default_branch_id and self.default_branch.store_id != self.store_id:
            raise ValidationError({"default_branch": "Branch must belong to the user's store."})

    def has_role(self, minimum: str) -> bool:
        return bool(self.store_id) and role_at_least(self.role, minimum)

    @property
    def is_owner(self) -> bool:
        return self.role == Role.OWNER

    @property
    def full_name(self) -> str:
        return self.get_full_name() or self.username


class UserBranch(TimeStampedModel):
    """Branches a manager or cashier may work in. Owners have every branch."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="branch_links")
    branch = models.ForeignKey("tenants.Branch", on_delete=models.CASCADE, related_name="user_links")

    class Meta:
        verbose_name = "user branch"
        constraints = [
            models.UniqueConstraint(fields=["user", "branch"], name="uniq_user_branch"),
        ]

    def clean(self):
        if self.user.store_id != self.branch.store_id:
            raise ValidationError("Branch must belong to the user's store.")

    def __str__(self):
        return f"{self.user} → {self.branch}"
