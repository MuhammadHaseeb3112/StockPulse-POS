"""
Stock per variant per branch, and every change to it, forever.
Golden rule 3: stock changes only through inventory.services.move_stock().
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import TenantModel

QTY = {"max_digits": 12, "decimal_places": 3}


class MovementType(models.TextChoices):
    OPENING = "opening", "Opening stock"
    PURCHASE = "purchase", "Received"
    SALE = "sale", "Sale"
    RETURN = "return", "Return"
    VOID = "void", "Void"
    TRANSFER_OUT = "transfer_out", "Transfer out"
    TRANSFER_IN = "transfer_in", "Transfer in"
    ADJUSTMENT = "adjustment", "Adjustment"


class AdjustReason(models.TextChoices):
    DAMAGED = "damaged", "Damaged"
    LOST = "lost", "Lost / theft"
    CUT_PIECE_WASTE = "cut_piece_waste", "Cut piece waste"
    GIFT_PERSONAL = "gift_personal", "Gift / personal use"
    COUNT_CORRECTION = "count_correction", "Count correction"
    FOUND_EXTRA = "found_extra", "Found extra"


# Reasons that can only take stock out (−) or only put it in (+). Count correction can do both.
REASONS_OUT = {
    AdjustReason.DAMAGED,
    AdjustReason.LOST,
    AdjustReason.CUT_PIECE_WASTE,
    AdjustReason.GIFT_PERSONAL,
}
REASONS_IN = {AdjustReason.FOUND_EXTRA}


class StockItem(TenantModel):
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, related_name="stock_items"
    )
    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="stock_items")
    quantity = models.DecimalField(**QTY, default=Decimal("0"))

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["variant", "branch"], name="uniq_stock_item"),
        ]

    def __str__(self):
        return f"{self.variant} @ {self.branch.code}: {self.quantity}"


class StockMovement(TenantModel):
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="movements")
    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    reason = models.CharField(max_length=20, choices=AdjustReason.choices, blank=True)
    quantity = models.DecimalField(**QTY, help_text="+ in, − out")
    balance_after = models.DecimalField(**QTY)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    reference = models.CharField(max_length=40, blank=True, help_text="Bill, return or transfer number.")
    note = models.CharField(max_length=255, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["store", "branch", "created_at"]),
            models.Index(fields=["variant", "branch"]),
        ]

    def __str__(self):
        return f"{self.movement_type} {self.quantity} {self.variant}"
