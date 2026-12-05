"""
Promotions (docs/BUSINESS_RULES.md §11): Eid / season sales that change the price for some dates.

A promotion has a type and value, dates, branches (all or selected) and target rows.
A variant matches a target row when all filled fields of the row match. The best price wins; no stacking.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TenantModel


class PromoType(models.TextChoices):
    PERCENT = "percent", "Percent off"
    AMOUNT_OFF = "amount_off", "Amount off (Rs)"
    FIXED_PRICE = "fixed_price", "Fixed price (Rs)"


class Promotion(TenantModel):
    name = models.CharField(max_length=120)
    promo_type = models.CharField(max_length=12, choices=PromoType.choices)
    value = models.DecimalField(
        max_digits=12, decimal_places=2, help_text="20 (%), 300 (Rs off) or 1500 (new price in Rs)."
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    all_branches = models.BooleanField(default=True)
    branches = models.ManyToManyField(
        "tenants.Branch", through="PromotionBranch", related_name="+", blank=True
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-starts_at", "-id"]
        indexes = [
            models.Index(fields=["store", "is_active", "starts_at", "ends_at"], name="promo_active_idx")
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")), name="promo_ends_after_start"
            ),
            models.CheckConstraint(condition=Q(value__gte=Decimal("0")), name="promo_value_not_negative"),
        ]

    def __str__(self):
        return self.name

    def status_at(self, at) -> str:
        """`off`, `upcoming`, `running` or `ended` at a moment."""
        if not self.is_active:
            return "off"
        if at < self.starts_at:
            return "upcoming"
        if at >= self.ends_at:
            return "ended"
        return "running"


class PromotionBranch(models.Model):
    """Branches of a promotion when `all_branches` is off."""

    promotion = models.ForeignKey(Promotion, on_delete=models.CASCADE, related_name="branch_links")
    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["promotion", "branch"], name="uniq_promotion_branch"),
        ]

    def __str__(self):
        return f"{self.promotion_id} → {self.branch_id}"


class PromotionTarget(models.Model):
    """What a promotion applies to. Any of the fields may be filled; all filled fields must match."""

    promotion = models.ForeignKey(Promotion, on_delete=models.CASCADE, related_name="targets")
    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        help_text="Also matches its sub-categories.",
    )
    brand = models.ForeignKey(
        "catalog.Brand", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    size = models.CharField(max_length=40, blank=True)
    color = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["promotion_id", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__isnull=False)
                | Q(brand__isnull=False)
                | Q(product__isnull=False)
                | Q(variant__isnull=False)
                | ~Q(size="")
                | ~Q(color=""),
                name="promo_target_not_empty",
            ),
        ]

    def __str__(self):
        parts = [
            f"category={self.category_id}" if self.category_id else "",
            f"brand={self.brand_id}" if self.brand_id else "",
            f"product={self.product_id}" if self.product_id else "",
            f"variant={self.variant_id}" if self.variant_id else "",
            f"size={self.size}" if self.size else "",
            f"color={self.color}" if self.color else "",
        ]
        return " + ".join(p for p in parts if p)
