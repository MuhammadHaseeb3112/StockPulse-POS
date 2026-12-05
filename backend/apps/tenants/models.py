"""
Store (the tenant), its settings, Branch and PaymentAccount.

StockPulse is for Pakistan: the currency is always PKR. It is stored for safety but never
shown or edited anywhere.
"""

from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TenantModel, TimeStampedModel

PKR = "PKR"
PERCENT = [MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))]


class LabelMode(models.TextChoices):
    A4_SHEET = "a4_sheet", "A4 sheet"
    LABEL_PRINTER = "label_printer", "Label printer"


class StoreType(models.TextChoices):
    """What the shop sells. Decides the default units/size sets and a few labels (BUSINESS_RULES §4)."""

    CLOTHING = "clothing", "Clothing"
    FOOTWEAR = "footwear", "Footwear"
    BOTH = "both", "Clothing & Footwear"


class Store(TimeStampedModel):
    # --- identity
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    ntn = models.CharField("NTN", max_length=30, blank=True)
    currency = models.CharField(max_length=3, default=PKR, editable=False)
    store_type = models.CharField(
        max_length=20,
        choices=StoreType.choices,
        default=StoreType.CLOTHING,
        help_text="Set by Super Admin only. Changing it never changes existing products or bills.",
    )
    is_active = models.BooleanField(
        default=True, help_text="Inactive store: its users cannot log in (for example, unpaid)."
    )

    # --- tax
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00"), validators=PERCENT, help_text="Percent."
    )
    prices_include_tax = models.BooleanField(default=True)

    # --- rules (docs/BUSINESS_RULES.md)
    cashier_max_discount_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("10.00"), validators=PERCENT
    )
    managers_can_see_cost = models.BooleanField(default=False)
    cashiers_can_give_credit = models.BooleanField(default=True)
    allow_manual_discount_on_promo = models.BooleanField(default=False)
    allow_negative_stock = models.BooleanField(default=False)
    return_days_limit = models.PositiveSmallIntegerField(default=14, validators=[MaxValueValidator(365)])

    # --- printing
    receipt_header = models.TextField(blank=True)
    receipt_footer = models.TextField(blank=True)
    label_mode = models.CharField(max_length=20, choices=LabelMode.choices, default=LabelMode.A4_SHEET)
    label_show_sku = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self.currency = PKR
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Branch(TenantModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, help_text="Short code used in bill numbers, e.g. MAIN.")
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        verbose_name_plural = "branches"
        constraints = [
            models.UniqueConstraint(fields=["store", "code"], name="uniq_branch_code_per_store"),
        ]

    def save(self, *args, **kwargs):
        self.code = (self.code or "").strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.code})"


class PaymentAccountType(models.TextChoices):
    CASH = "cash", "Cash"
    BANK = "bank", "Bank"
    JAZZCASH = "jazzcash", "JazzCash"
    EASYPAISA = "easypaisa", "EasyPaisa"
    CARD = "card", "Card machine"


class PaymentAccount(TenantModel):
    """Where non-cash money goes, e.g. "Meezan – Owner" or "JazzCash 0300…". Set by the owner."""

    name = models.CharField(max_length=100)
    account_type = models.CharField(max_length=20, choices=PaymentAccountType.choices)
    account_number = models.CharField(
        max_length=50, blank=True, help_text="Shown to customers (for example on udhaar reminders)."
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        constraints = [
            models.UniqueConstraint(fields=["store", "name"], name="uniq_payment_account_name_per_store"),
        ]

    def __str__(self):
        return self.name


class DocumentType(models.TextChoices):
    SALE = "sale", "Sale"
    RETURN = "return", "Return"
    TRANSFER = "transfer", "Transfer"
    PAYMENT = "payment", "Payment"


DOCUMENT_PREFIX = {
    DocumentType.SALE: "S",
    DocumentType.RETURN: "R",
    DocumentType.TRANSFER: "T",
    DocumentType.PAYMENT: "P",
}


class DocumentCounter(models.Model):
    """Last number used per branch and document type. Locked with SELECT ... FOR UPDATE."""

    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="+")
    doc_type = models.CharField(max_length=20, choices=DocumentType.choices)
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["branch", "doc_type"], name="uniq_document_counter"),
        ]

    def __str__(self):
        return f"{self.branch.code} {self.doc_type} {self.last_number}"


class DemoRecord(models.Model):
    """
    A row made by `manage.py seed_demo`. `seed_demo --reset` deletes only the rows listed here,
    so the store's own products, customers and bills are never touched.
    """

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="+")
    model = models.CharField(max_length=60, help_text='Model label, e.g. "sales.sale".')
    object_id = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["model", "object_id"], name="uniq_demo_record"),
        ]
        indexes = [models.Index(fields=["store", "model"], name="demo_record_store_idx")]

    def __str__(self):
        return f"{self.model} {self.object_id}"
