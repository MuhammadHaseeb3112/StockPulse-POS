"""Bills, bill lines, payments at billing, held bills. docs/BUSINESS_RULES.md §8, §10."""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import TenantModel
from apps.tenants.models import PaymentAccountType

ZERO = Decimal("0.00")


class SaleStatus(models.TextChoices):
    COMPLETED = "completed", "Completed"
    VOIDED = "voided", "Voided"


class PaymentStatus(models.TextChoices):
    PAID = "paid", "Paid"
    PARTIAL = "partial", "Partly paid"
    UNPAID = "unpaid", "Unpaid"


class PaymentMethod(models.TextChoices):
    """How money was taken at the till. Account methods match PaymentAccount types."""

    CASH = "cash", "Cash"
    BANK = "bank", "Bank"
    JAZZCASH = "jazzcash", "JazzCash"
    EASYPAISA = "easypaisa", "EasyPaisa"
    CARD = "card", "Card machine"
    VOUCHER = "voucher", "Store credit voucher"
    EXCHANGE = "exchange", "Exchange credit"


ACCOUNT_METHODS = {c.value for c in PaymentAccountType}


def money_field(**kwargs):
    kwargs.setdefault("default", ZERO)
    return models.DecimalField(max_digits=12, decimal_places=2, **kwargs)


class Sale(TenantModel):
    uuid = models.UUIDField(help_text="Sent by the till; the same uuid twice returns the first bill.")
    number = models.CharField(max_length=30)
    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="+")
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, null=True, blank=True, related_name="sales"
    )
    customer_name = models.CharField(max_length=120, blank=True)
    customer_phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=10, choices=SaleStatus.choices, default=SaleStatus.COMPLETED)

    subtotal = money_field(help_text="List prices × quantity.")
    promotion_discount = money_field()
    manual_discount = money_field()
    discount_total = money_field()
    tax_total = money_field()
    total = money_field()
    received_total = money_field(help_text="All money received at billing.")
    change_given = money_field(help_text="Always cash.")
    paid_total = money_field(help_text="Money applied to this bill (at billing + later payments).")
    returned_total = money_field(help_text="Refunds/credit from returns (Phase 1B part 3).")
    balance_due = money_field()
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices)
    due_date = models.DateField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            # Money on a bill is never negative (database guard, see docs/DATABASE.md).
            models.CheckConstraint(condition=models.Q(subtotal__gte=0), name="sale_subtotal_not_negative"),
            models.CheckConstraint(
                condition=models.Q(promotion_discount__gte=0), name="sale_promotion_discount_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(manual_discount__gte=0), name="sale_manual_discount_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(discount_total__gte=0), name="sale_discount_total_not_negative"
            ),
            models.CheckConstraint(condition=models.Q(tax_total__gte=0), name="sale_tax_total_not_negative"),
            models.CheckConstraint(condition=models.Q(total__gte=0), name="sale_total_not_negative"),
            models.CheckConstraint(
                condition=models.Q(received_total__gte=0), name="sale_received_total_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(change_given__gte=0), name="sale_change_given_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(paid_total__gte=0), name="sale_paid_total_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(returned_total__gte=0), name="sale_returned_total_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(balance_due__gte=0), name="sale_balance_due_not_negative"
            ),
            models.UniqueConstraint(fields=["store", "uuid"], name="uniq_sale_uuid_per_store"),
            models.UniqueConstraint(fields=["store", "number"], name="uniq_sale_number_per_store"),
        ]
        indexes = [
            models.Index(fields=["store", "branch", "created_at"], name="sale_branch_date_idx"),
            models.Index(fields=["store", "payment_status", "due_date"], name="sale_due_idx"),
        ]

    def __str__(self):
        return self.number


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="+")
    # Snapshot: the bill never changes when the product is renamed or repriced.
    product_name = models.CharField(max_length=150)
    article_no = models.CharField(max_length=40, blank=True)
    size = models.CharField(max_length=40, blank=True)
    color = models.CharField(max_length=40, blank=True)
    sku = models.CharField(max_length=80)
    barcode = models.CharField(max_length=40)
    unit_short = models.CharField(max_length=10)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    list_price = money_field()
    promotion = models.ForeignKey(
        "promotions.Promotion", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    promotion_name = models.CharField(max_length=120, blank=True)
    promotion_discount = money_field()
    manual_discount = money_field(help_text="Line discount + this line's share of the bill discount.")
    tax_amount = money_field()
    line_total = money_field(help_text="What the customer pays for this line.")
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Cost at sale time (empty = missing).",
    )
    returned_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0"))

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="saleitem_quantity_positive"),
            models.CheckConstraint(
                condition=models.Q(list_price__gte=0), name="saleitem_list_price_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(line_total__gte=0), name="saleitem_line_total_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(returned_quantity__gte=0), name="saleitem_returned_quantity_not_negative"
            ),
        ]
        ordering = ["sale_id", "id"]

    def __str__(self):
        return f"{self.sku} × {self.quantity}"


class Payment(models.Model):
    """Money received at billing. Later udhaar payments are customers.CustomerPayment."""

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    account = models.ForeignKey(
        "tenants.PaymentAccount", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    amount = money_field()
    reference = models.CharField(max_length=60, blank=True)
    voucher = models.ForeignKey(
        "returns.StoreCreditVoucher", on_delete=models.PROTECT, null=True, blank=True, related_name="payments"
    )

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_amount_positive"),
        ]
        ordering = ["sale_id", "id"]

    def __str__(self):
        return f"{self.method} {self.amount}"


class HeldSale(TenantModel):
    """A cart put aside at the till (customer went to get money); resumed later."""

    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="+")
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    label = models.CharField(max_length=60, blank=True)
    cart = models.JSONField(default=dict)

    class Meta:
        ordering = ["-created_at", "-id"]
