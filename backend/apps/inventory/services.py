"""
Stock actions. Golden rule 3: stock changes only through move_stock(), which always writes a
StockMovement row and keeps StockItem.quantity in step.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework import status

from apps.core.exceptions import BusinessError
from apps.core.money import money, qty
from apps.tenants.models import Branch, DocumentType
from apps.tenants.services import next_document_number

from .models import REASONS_IN, REASONS_OUT, AdjustReason, MovementType, StockItem, StockMovement

OUTGOING_TYPES = {MovementType.SALE, MovementType.TRANSFER_OUT, MovementType.ADJUSTMENT}


def _check_same_store(variant, branch):
    if variant.store_id != branch.store_id:
        raise BusinessError("Item and branch belong to different stores.", "store_mismatch")


@transaction.atomic
def move_stock(
    *,
    variant,
    branch: Branch,
    quantity,
    movement_type: str,
    user=None,
    reason: str = "",
    unit_cost=None,
    reference: str = "",
    note: str = "",
) -> StockMovement:
    """
    Change the stock of one variant in one branch by `quantity` (+ in, − out).
    Quantity must respect the unit (Piece = whole numbers). Stock may not go below zero
    unless the store allows negative stock.
    """
    _check_same_store(variant, branch)
    unit = variant.product.unit
    change = qty(quantity, allow_decimal=unit.allow_decimal)
    if change == 0:
        raise BusinessError(
            "Quantity cannot be zero.", "bad_quantity", fields={"quantity": ["Cannot be zero."]}
        )

    item, _ = StockItem.objects.get_or_create(store_id=variant.store_id, variant=variant, branch=branch)
    item = StockItem.objects.select_for_update().get(pk=item.pk)
    new_balance = item.quantity + change

    if change < 0 and new_balance < 0 and not branch.store.allow_negative_stock:
        have = f"{item.quantity.normalize():f} {unit.short_name}"
        raise BusinessError(
            f"Not enough stock for {variant.sku}: {have} in {branch.code}.",
            "insufficient_stock",
            fields={"quantity": ["Not enough stock."]},
        )

    item.quantity = new_balance
    item.save(update_fields=["quantity", "updated_at"])
    return StockMovement.objects.create(
        store_id=variant.store_id,
        variant=variant,
        branch=branch,
        movement_type=movement_type,
        reason=reason,
        quantity=change,
        balance_after=new_balance,
        unit_cost=money(unit_cost) if unit_cost is not None else None,
        reference=reference,
        note=note[:255],
        user=user,
    )


def stock_of(variant, branch) -> Decimal:
    item = StockItem.objects.filter(variant=variant, branch=branch).only("quantity").first()
    return item.quantity if item else Decimal("0")


def _variants_by_id(store_id, ids):
    from apps.catalog.models import ProductVariant

    variants = ProductVariant.objects.for_store(store_id).select_related("product__unit").filter(pk__in=ids)
    found = {v.pk: v for v in variants}
    missing = [i for i in ids if i not in found]
    if missing:
        raise BusinessError(
            "Some items were not found.", "variant_not_found", fields={"lines": ["Unknown item."]}
        )
    return found


@transaction.atomic
def receive_stock(*, user, branch: Branch, lines: list[dict], reference: str = "", note: str = "") -> list:
    """New stock arrived (purchase). lines: [{variant, quantity, unit_cost?}]."""
    if not lines:
        raise BusinessError("Add at least one item.", "empty_lines")
    variants = _variants_by_id(branch.store_id, [int(line["variant"]) for line in lines])
    movements = []
    for line in lines:
        variant = variants[int(line["variant"])]
        amount = qty(line["quantity"], allow_decimal=variant.product.unit.allow_decimal)
        if amount <= 0:
            raise BusinessError("Quantity must be more than zero.", "bad_quantity")
        cost = line.get("unit_cost")
        movements.append(
            move_stock(
                variant=variant,
                branch=branch,
                quantity=amount,
                movement_type=MovementType.PURCHASE,
                user=user,
                unit_cost=cost if cost is not None else variant.effective_cost,
                reference=reference,
                note=note,
            )
        )
    return movements


@transaction.atomic
def adjust_stock(
    *, user, branch: Branch, variant, reason: str, quantity_change=None, counted=None, note: str = ""
) -> StockMovement:
    """
    Fix stock with a reason (BUSINESS_RULES §6). Give either `quantity_change` (+/−) or `counted`
    (what was physically counted; the difference is applied). Saves the cost for the stock-loss report.
    """
    _check_same_store(variant, branch)
    if reason not in AdjustReason.values:
        raise BusinessError("Choose a reason.", "bad_reason", fields={"reason": ["Invalid reason."]})
    if (quantity_change is None) == (counted is None):
        raise BusinessError("Give the change or the counted quantity.", "bad_quantity")

    allow_decimal = variant.product.unit.allow_decimal
    if counted is not None:
        counted_qty = qty(counted, allow_decimal=allow_decimal)
        if counted_qty < 0:
            raise BusinessError("Counted quantity cannot be negative.", "bad_quantity")
        change = counted_qty - stock_of(variant, branch)
    else:
        change = qty(quantity_change, allow_decimal=allow_decimal)

    if change == 0:
        raise BusinessError("Nothing to change: stock is already this amount.", "no_change")
    if reason in REASONS_OUT and change > 0:
        raise BusinessError("This reason can only reduce stock.", "reason_needs_decrease")
    if reason in REASONS_IN and change < 0:
        raise BusinessError("This reason can only increase stock.", "reason_needs_increase")

    return move_stock(
        variant=variant,
        branch=branch,
        quantity=change,
        movement_type=MovementType.ADJUSTMENT,
        user=user,
        reason=reason,
        unit_cost=variant.effective_cost,
        note=note,
    )


@transaction.atomic
def transfer_stock(*, user, from_branch: Branch, to_branch: Branch, lines: list[dict], note: str = "") -> str:
    """Move stock to another branch of the same store at once. Returns the transfer number."""
    if from_branch.pk == to_branch.pk:
        raise BusinessError(
            "Choose a different branch.", "same_branch", fields={"to_branch": ["Same branch."]}
        )
    if to_branch.store_id != from_branch.store_id or not to_branch.is_active:
        raise BusinessError("Branch not found.", "branch_not_allowed", status_code=status.HTTP_403_FORBIDDEN)
    if not lines:
        raise BusinessError("Add at least one item.", "empty_lines")

    number = next_document_number(branch=from_branch, doc_type=DocumentType.TRANSFER)
    variants = _variants_by_id(from_branch.store_id, [int(line["variant"]) for line in lines])
    for line in lines:
        variant = variants[int(line["variant"])]
        amount = qty(line["quantity"], allow_decimal=variant.product.unit.allow_decimal)
        if amount <= 0:
            raise BusinessError("Quantity must be more than zero.", "bad_quantity")
        common = {"variant": variant, "user": user, "unit_cost": variant.effective_cost, "reference": number}
        move_stock(
            branch=from_branch,
            quantity=-amount,
            movement_type=MovementType.TRANSFER_OUT,
            note=f"To {to_branch.code}. {note}".strip(),
            **common,
        )
        move_stock(
            branch=to_branch,
            quantity=amount,
            movement_type=MovementType.TRANSFER_IN,
            note=f"From {from_branch.code}. {note}".strip(),
            **common,
        )
    return number
