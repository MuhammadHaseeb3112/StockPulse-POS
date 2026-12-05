"""Create and change promotions. Manager or owner only (checked in the view and here)."""

from decimal import Decimal

from django.db import transaction

from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.core.exceptions import BusinessError
from apps.core.money import money
from apps.core.roles import Role, role_at_least
from apps.tenants.models import Branch

from .models import Promotion, PromotionBranch, PromotionTarget, PromoType

MAX_TARGETS = 200
HUNDRED = Decimal("100")
TARGET_REFS = {"category": Category, "brand": Brand, "product": Product, "variant": ProductVariant}


def _field_error(message, code, field):
    return BusinessError(message, code, fields={field: [message]})


def _check_value(promo_type, value):
    if promo_type not in PromoType.values:
        raise _field_error("Choose a promotion type.", "bad_promo_type", "promo_type")
    if value is None:
        raise _field_error("Value is required.", "bad_value", "value")
    value = money(value)
    if value <= 0:
        raise _field_error("Value must be more than zero.", "bad_value", "value")
    if promo_type == PromoType.PERCENT and value > HUNDRED:
        raise _field_error("Percent cannot be more than 100.", "bad_value", "value")
    return value


def _clean_targets(store_id, rows):
    if not rows:
        raise _field_error(
            "Add at least one item, category, brand, size or color.", "targets_required", "targets"
        )
    if len(rows) > MAX_TARGETS:
        raise _field_error(
            f"A promotion can have at most {MAX_TARGETS} target rows.", "too_many_targets", "targets"
        )
    cleaned = []
    for row in rows:
        target = {"size": (row.get("size") or "").strip(), "color": (row.get("color") or "").strip()}
        for field, model in TARGET_REFS.items():
            pk = row.get(field)
            obj = None
            if pk is not None:
                obj = model.objects.for_store(store_id).filter(pk=pk).first()
                if obj is None:
                    raise _field_error(f"{field.title()} not found.", f"invalid_{field}", "targets")
            target[field] = obj
        if not any(target.values()):
            raise _field_error("Each target row needs at least one field.", "empty_target", "targets")
        variant, product = target["variant"], target["product"]
        if variant is not None and product is not None and variant.product_id != product.id:
            raise _field_error(
                "This variant is not part of that product.", "variant_not_in_product", "targets"
            )
        key = tuple((k, getattr(v, "pk", v)) for k, v in sorted(target.items()))
        if key not in {c[0] for c in cleaned}:
            cleaned.append((key, target))
    return [t for _, t in cleaned]


def _clean_branches(store_id, branch_ids):
    branch_ids = list(dict.fromkeys(branch_ids or []))
    if not branch_ids:
        raise _field_error(
            "Choose at least one branch or turn on all branches.", "branches_required", "branches"
        )
    branches = list(Branch.objects.for_store(store_id).filter(pk__in=branch_ids))
    if len(branches) != len(branch_ids):
        raise _field_error("Branch not found.", "invalid_branch", "branches")
    return branches


@transaction.atomic
def save_promotion(*, user, data, instance=None) -> Promotion:
    """Create (instance None) or change a promotion. `targets` and `branches` replace the old rows."""
    if not role_at_least(user.role, Role.MANAGER):
        raise BusinessError(
            "Only a manager or the owner can change promotions.", "permission_denied", status_code=403
        )
    store_id = user.store_id
    current = instance or Promotion(store_id=store_id, created_by=user, all_branches=True, is_active=True)

    name = (data.get("name", current.name) or "").strip()
    if not name:
        raise _field_error("Name is required.", "name_required", "name")
    promo_type = data.get("promo_type", current.promo_type)
    value = _check_value(promo_type, data.get("value", current.value))
    starts_at = data.get("starts_at", current.starts_at)
    ends_at = data.get("ends_at", current.ends_at)
    if starts_at is None or ends_at is None:
        raise _field_error(
            "Start and end date are required.",
            "dates_required",
            "starts_at" if starts_at is None else "ends_at",
        )
    if ends_at <= starts_at:
        raise _field_error("End must be after the start.", "bad_dates", "ends_at")
    all_branches = data.get("all_branches", current.all_branches)

    targets = None
    if instance is None or "targets" in data:
        targets = _clean_targets(store_id, data.get("targets"))
    branches = None
    if not all_branches and (instance is None or "branches" in data or "all_branches" in data):
        branch_ids = data.get("branches")
        if branch_ids is None and instance is not None:
            branch_ids = list(instance.branch_links.values_list("branch_id", flat=True))
        branches = _clean_branches(store_id, branch_ids)

    current.name = name
    current.promo_type = promo_type
    current.value = value
    current.starts_at = starts_at
    current.ends_at = ends_at
    current.all_branches = all_branches
    if "is_active" in data:
        current.is_active = data["is_active"]
    current.save()

    if all_branches:
        current.branch_links.all().delete()
    elif branches is not None:
        current.branch_links.all().delete()
        PromotionBranch.objects.bulk_create([PromotionBranch(promotion=current, branch=b) for b in branches])
    if targets is not None:
        current.targets.all().delete()
        PromotionTarget.objects.bulk_create([PromotionTarget(promotion=current, **t) for t in targets])
    return current
