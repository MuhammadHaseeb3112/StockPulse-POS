"""Customers, udhaar khata (ledger), later payments (vasooli). docs/BUSINESS_RULES.md §8."""

from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import TenantModel


class Customer(TenantModel):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, help_text="Mobile number, stored as 03XXXXXXXXX.")
    address = models.CharField(max_length=255, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    credit_limit = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, help_text="Empty = no limit."
    )
    balance = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00"), help_text="Udhaar owed (sum of the khata)."
    )
    total_spent = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        constraints = [
            models.UniqueConstraint(fields=["store", "phone"], name="uniq_customer_phone_per_store"),
        ]
        indexes = [models.Index(Lower("name"), "store", name="customer_name_idx")]

    def __str__(self):
        return f"{self.name} ({self.phone})"


class LedgerEntryType(models.TextChoices):
    SALE_CREDIT = "sale_credit", "Bill on udhaar"
    PAYMENT = "payment", "Payment received"
    RETURN_CREDIT = "return_credit", "Return"
    SALE_VOID = "sale_void", "Bill voided"
    ADJUSTMENT = "adjustment", "Correction"


class CustomerLedgerEntry(TenantModel):
    """One khata row. amount: + customer owes more, − owes less."""

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="ledger")
    entry_type = models.CharField(max_length=20, choices=LedgerEntryType.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    balance_after = models.DecimalField(max_digits=12, decimal_places=2)
    sale = models.ForeignKey("sales.Sale", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    customer_payment = models.ForeignKey(
        "CustomerPayment", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    note = models.CharField(max_length=255, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")

    class Meta:
        ordering = ["customer_id", "created_at", "id"]


def slip_path(instance, filename):
    return f"slips/{instance.store_id}/{filename}"


class CustomerPayment(TenantModel):
    """Money received later against udhaar bills (vasooli)."""

    number = models.CharField(max_length=30)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="payments")
    branch = models.ForeignKey("tenants.Branch", on_delete=models.PROTECT, related_name="+")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=20)
    account = models.ForeignKey(
        "tenants.PaymentAccount", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    reference = models.CharField(max_length=60, blank=True)
    slip = models.FileField(
        upload_to=slip_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])],
    )
    note = models.CharField(max_length=255, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="customerpayment_amount_positive"),
            models.UniqueConstraint(fields=["store", "number"], name="uniq_customer_payment_number"),
        ]
        indexes = [models.Index(fields=["store", "branch", "created_at"], name="custpay_branch_date_idx")]


class PaymentAllocation(models.Model):
    """Which bills a later payment cleared."""

    customer_payment = models.ForeignKey(
        CustomerPayment, on_delete=models.CASCADE, related_name="allocations"
    )
    sale = models.ForeignKey("sales.Sale", on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        return f"{self.customer_payment_id} → {self.sale_id}: {self.amount}"
