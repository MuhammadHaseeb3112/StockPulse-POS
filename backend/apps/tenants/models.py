"""
Store (the tenant) and Branch.

Phase 0 has only the fields the core needs. Store settings (discount limit, cost visibility,
credit, labels ...), DocumentCounter and PaymentAccount are added in Phase 1A.
"""

from django.db import models

from apps.core.models import TenantModel, TimeStampedModel


class Store(TimeStampedModel):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    ntn = models.CharField("NTN", max_length=30, blank=True)
    currency = models.CharField(max_length=3, default="PKR")
    is_active = models.BooleanField(
        default=True, help_text="Inactive store: its users cannot log in (for example, unpaid)."
    )

    class Meta:
        ordering = ["name"]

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
