"""
Catalog: units, size sets, colors, categories, brands, products and variants.
Rules: docs/BUSINESS_RULES.md §3–§5.
"""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import TenantModel

MONEY = {"max_digits": 12, "decimal_places": 2}
QTY = {"max_digits": 12, "decimal_places": 3}
NOT_NEGATIVE = [MinValueValidator(Decimal("0"))]


class Unit(TenantModel):
    """Piece / Meter / Yard (seeded) plus the store's own units. Piece takes whole numbers only."""

    name = models.CharField(max_length=50)
    short_name = models.CharField(max_length=10)
    allow_decimal = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "store", name="uniq_unit_name_per_store"),
        ]

    def __str__(self):
        return self.name


class SizeSet(TenantModel):
    """A named, ordered list of sizes, e.g. Shirt sizes: S, M, L, XL, XXL."""

    name = models.CharField(max_length=60)
    values = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "store", name="uniq_size_set_name_per_store"),
        ]

    def __str__(self):
        return self.name


class Color(TenantModel):
    """Store color list. Grows by itself from the product form. "black" = "Black"."""

    name = models.CharField(max_length=40)

    class Meta:
        ordering = ["store_id", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "store", name="uniq_color_name_per_store"),
        ]

    def __str__(self):
        return self.name


class Category(TenantModel):
    name = models.CharField(max_length=80)
    parent = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="children"
    )
    default_unit = models.ForeignKey(Unit, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    default_size_set = models.ForeignKey(
        SizeSet, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(Lower("name"), "store", name="uniq_category_name_per_store"),
        ]

    def __str__(self):
        return self.name


class Brand(TenantModel):
    name = models.CharField(max_length=80)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["store_id", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "store", name="uniq_brand_name_per_store"),
        ]

    def __str__(self):
        return self.name


class Gender(models.TextChoices):
    MEN = "men", "Men"
    WOMEN = "women", "Women"
    KIDS = "kids", "Kids"
    UNISEX = "unisex", "Unisex"


class Product(TenantModel):
    """One design / article. Sold through its variants (size + color)."""

    name = models.CharField(max_length=150)
    article_no = models.CharField(max_length=40, help_text="Typed by the user, e.g. WW-101.")
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, null=True, blank=True, related_name="products"
    )
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, null=True, blank=True, related_name="products")
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name="products")
    gender = models.CharField(max_length=10, choices=Gender.choices, blank=True)
    fabric = models.CharField(max_length=60, blank=True)
    season = models.CharField(max_length=40, blank=True)
    sale_price = models.DecimalField(**MONEY, validators=NOT_NEGATIVE)
    cost_price = models.DecimalField(**MONEY, null=True, blank=True, validators=NOT_NEGATIVE)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(Lower("article_no"), "store", name="uniq_article_per_store"),
        ]
        indexes = [models.Index(fields=["store", "article_no"])]

    def __str__(self):
        return f"{self.article_no} {self.name}"


class ProductVariant(TenantModel):
    """One sellable size + color of a product. Empty size/color = the product's single default variant."""

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="variants")
    size = models.CharField(max_length=40, blank=True)
    color = models.CharField(max_length=40, blank=True)
    sku = models.CharField(max_length=80)
    barcode = models.CharField(max_length=40)
    sale_price = models.DecimalField(**MONEY, null=True, blank=True, validators=NOT_NEGATIVE)
    cost_price = models.DecimalField(**MONEY, null=True, blank=True, validators=NOT_NEGATIVE)
    low_stock_level = models.DecimalField(**QTY, default=Decimal("0"), validators=NOT_NEGATIVE)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["product_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "size", "color"], name="uniq_variant_size_color"),
            models.UniqueConstraint(fields=["store", "sku"], name="uniq_sku_per_store"),
            models.UniqueConstraint(fields=["store", "barcode"], name="uniq_barcode_per_store"),
        ]

    def __str__(self):
        return self.sku

    @property
    def effective_price(self) -> Decimal:
        return self.sale_price if self.sale_price is not None else self.product.sale_price

    @property
    def effective_cost(self) -> Decimal | None:
        return self.cost_price if self.cost_price is not None else self.product.cost_price
