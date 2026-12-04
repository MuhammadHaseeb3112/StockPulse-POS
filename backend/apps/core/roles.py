"""Role ladder: owner ⊃ manager ⊃ cashier. A higher role can do everything a lower role can."""

from django.db import models


class Role(models.TextChoices):
    OWNER = "owner", "Owner"
    MANAGER = "manager", "Manager"
    CASHIER = "cashier", "Cashier"


ROLE_RANK = {Role.CASHIER: 1, Role.MANAGER: 2, Role.OWNER: 3}


def role_at_least(role: str | None, minimum: str) -> bool:
    """True when `role` is equal to or higher than `minimum` on the ladder."""
    return ROLE_RANK.get(role, 0) >= ROLE_RANK[minimum]
