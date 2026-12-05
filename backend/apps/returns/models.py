"""Returns, exchanges and store credit vouchers. docs/BUSINESS_RULES.md §9."""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import TenantModel

ZERO = Decimal("0.00")


class RefundMethod(models.TextChoices):
    CASH = "cash", "Cash"
    ACCOUNT = "account", "To account"
    VOUCHER = "voucher", "Store credit voucher"


class ItemCondition(models.TextChoices):
    RESTOCK = "restock", "Back to stock"
    DAMAGED = "damaged", "Damaged"


def money_field(**kwargs):
    kwargs.setdefault("default", ZERO)
    return models.DecimalField(max_digits=12, decimal_places=2, **kwargs)


class StoreCreditVoucher(TenantModel):
    code = models.CharField(max_length=20)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, null=True, blank=True, related_name="vouchers"
    )
    amount = money_field()
    balance = money_field()
    expires_at = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="voucher_amount_not_negative"),
            models.CheckConstraint(condition=models.Q(balance__gte=0), name="voucher_balance_not_negative"),
            models.UniqueConstraint(fields=["store", "code"], name="uniq_voucher_code_per_store"),
        ]

    def __str__(self):
        return self.code


class Return(TenantModel):
    """A return is a separate document linked to the bill; the bill itself never changes its lines."""

    number = models.CharField(max_length=30)
    sale = models.ForeignKey("sales.Sale", on_delete=models.PROTECT, related_name="returns")
    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    refund_total = money_field(help_text="Value of the returned items (what the customer paid for them).")
    udhaar_reduced = money_field(help_text="Part used to reduce the bill's udhaar.")
    exchange_credit = money_field(help_text="Part used to pay the new bill in an exchange.")
    payout = money_field(help_text="Part given back by refund_method.")
    refund_method = models.CharField(max_length=10, choices=RefundMethod.choices, blank=True)
    refund_account = models.ForeignKey(
        "tenants.PaymentAccount", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    voucher = models.ForeignKey(
        StoreCreditVoucher, on_delete=models.PROTECT, null=True, blank=True, related_name="source_returns"
    )
    exchange_sale = models.ForeignKey(
        "sales.Sale", on_delete=models.PROTECT, null=True, blank=True, related_name="exchange_returns"
    )
    reason = models.CharField(max_length=255, blank=True)
    late_approved = models.BooleanField(
        default=False, help_text="Past the return days limit (manager/owner)."
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["store", "number"], name="uniq_return_number_per_store")
        ]
        indexes = [models.Index(fields=["store", "branch", "created_at"], name="return_branch_date_idx")]

    def __str__(self):
        return self.number


class ReturnItem(models.Model):
    ret = models.ForeignKey(Return, on_delete=models.CASCADE, related_name="items")
    sale_item = models.ForeignKey("sales.SaleItem", on_delete=models.PROTECT, related_name="return_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    refund_amount = money_field()
    condition = models.CharField(max_length=10, choices=ItemCondition.choices)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="returnitem_quantity_positive"),
            models.CheckConstraint(
                condition=models.Q(refund_amount__gte=0), name="returnitem_refund_amount_not_negative"
            ),
        ]
        ordering = ["ret_id", "id"]

    def __str__(self):
        return f"{self.sale_item_id} × {self.quantity}"
