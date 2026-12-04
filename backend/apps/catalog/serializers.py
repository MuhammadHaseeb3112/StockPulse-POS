"""
Catalog serializers. Golden rule 11: cost is removed from responses for users who may not see it
(cashiers always; managers unless the store allows it). Services ignore cost sent by them.
"""

from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.permissions import can_see_cost

from .models import Brand, Category, Color, Gender, Product, ProductVariant, SizeSet, Unit

COST_FIELDS = {"cost_price", "effective_cost", "own_cost_price"}


class CostHidingMixin:
    """Drops cost fields from the output when the request user may not see cost."""

    def _hide_cost(self) -> bool:
        cached = self.context.get("_hide_cost")
        if cached is None:
            request = self.context.get("request")
            cached = not (request and can_see_cost(request.user))
            self.context["_hide_cost"] = cached
        return cached

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self._hide_cost():
            for field in COST_FIELDS:
                data.pop(field, None)
        return data


def _qty_str(value: Decimal | None) -> str:
    return f"{(value or Decimal('0')):.3f}"


# ------------------------------------------------------------------ setup


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "name", "short_name", "allow_decimal", "is_active"]
        validators = []


class SizeSetSerializer(serializers.ModelSerializer):
    values = serializers.ListField(
        child=serializers.CharField(max_length=40, allow_blank=True), allow_empty=False
    )

    class Meta:
        model = SizeSet
        fields = ["id", "name", "values", "is_active"]
        validators = []


class ColorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Color
        fields = ["id", "name"]
        validators = []


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "parent", "default_unit", "default_size_set", "is_active"]
        validators = []


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "is_active"]
        validators = []


# --------------------------------------------------------------- products


class UnitMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "name", "short_name", "allow_decimal"]


class NamedSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class VariantSerializer(CostHidingMixin, serializers.ModelSerializer):
    """`sale_price`/`cost_price` are the variant's own values (null = follows the product)."""

    price = serializers.SerializerMethodField(help_text="Price the customer pays (before promotions).")
    effective_cost = serializers.SerializerMethodField()
    stock = serializers.SerializerMethodField(help_text="Stock in the current branch.")

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "product",
            "size",
            "color",
            "sku",
            "barcode",
            "sale_price",
            "cost_price",
            "price",
            "effective_cost",
            "low_stock_level",
            "stock",
            "is_active",
        ]

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_price(self, variant):
        return f"{variant.effective_price:.2f}"

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True))
    def get_effective_cost(self, variant):
        cost = variant.effective_cost
        return None if cost is None else f"{cost:.2f}"

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=3))
    def get_stock(self, variant):
        stock_map = self.context.get("stock_map", {})
        return _qty_str(stock_map.get(variant.pk))


class ProductSerializer(CostHidingMixin, serializers.ModelSerializer):
    unit = UnitMiniSerializer(read_only=True)
    category = serializers.SerializerMethodField()
    brand = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()
    total_stock = serializers.SerializerMethodField()
    price_min = serializers.SerializerMethodField()
    price_max = serializers.SerializerMethodField()
    unit_locked = serializers.SerializerMethodField()
    cost_missing = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "article_no",
            "category",
            "brand",
            "unit",
            "gender",
            "fabric",
            "season",
            "sale_price",
            "cost_price",
            "description",
            "is_active",
            "unit_locked",
            "cost_missing",
            "total_stock",
            "price_min",
            "price_max",
            "variants",
            "created_at",
        ]

    def _variants(self, product):
        return list(product.variants.all())

    @extend_schema_field(NamedSerializer(allow_null=True))
    def get_category(self, product):
        return {"id": product.category_id, "name": product.category.name} if product.category_id else None

    @extend_schema_field(NamedSerializer(allow_null=True))
    def get_brand(self, product):
        return {"id": product.brand_id, "name": product.brand.name} if product.brand_id else None

    @extend_schema_field(VariantSerializer(many=True))
    def get_variants(self, product):
        return VariantSerializer(self._variants(product), many=True, context=self.context).data

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=3))
    def get_total_stock(self, product):
        stock_map = self.context.get("stock_map", {})
        return _qty_str(
            sum((stock_map.get(v.pk, Decimal("0")) for v in self._variants(product)), Decimal("0"))
        )

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_price_min(self, product):
        prices = [v.effective_price for v in self._variants(product)] or [product.sale_price]
        return f"{min(prices):.2f}"

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_price_max(self, product):
        prices = [v.effective_price for v in self._variants(product)] or [product.sale_price]
        return f"{max(prices):.2f}"

    @extend_schema_field(serializers.BooleanField())
    def get_unit_locked(self, product):
        locked = self.context.get("locked_products")
        if locked is not None:
            return product.pk in locked
        from .services import unit_is_locked

        return unit_is_locked(product)

    @extend_schema_field(serializers.BooleanField())
    def get_cost_missing(self, product):
        if self._hide_cost():
            return False
        return any(v.effective_cost is None for v in self._variants(product))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self._hide_cost():
            data.pop("cost_missing", None)
        return data


# ------------------------------------------------------------ write shapes


class VariantRowSerializer(serializers.Serializer):
    size = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    color = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, required=False, default=Decimal("0"))
    sale_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    cost_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    barcode = serializers.CharField(max_length=40, required=False, allow_blank=True)
    low_stock_level = serializers.DecimalField(max_digits=12, decimal_places=3, required=False)


class ProductCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    article_no = serializers.CharField(max_length=40, required=False, allow_blank=True)
    category = serializers.IntegerField(required=False, allow_null=True)
    brand = serializers.IntegerField(required=False, allow_null=True)
    unit = serializers.IntegerField(required=False, allow_null=True)
    gender = serializers.ChoiceField(choices=Gender.choices, required=False, allow_blank=True)
    fabric = serializers.CharField(max_length=60, required=False, allow_blank=True)
    season = serializers.CharField(max_length=40, required=False, allow_blank=True)
    sale_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    cost_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    description = serializers.CharField(required=False, allow_blank=True)
    variants = VariantRowSerializer(many=True, required=False)


class ProductUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    article_no = serializers.CharField(max_length=40, required=False, allow_blank=True)
    category = serializers.IntegerField(required=False, allow_null=True)
    brand = serializers.IntegerField(required=False, allow_null=True)
    unit = serializers.IntegerField(required=False)
    gender = serializers.ChoiceField(choices=Gender.choices, required=False, allow_blank=True)
    fabric = serializers.CharField(max_length=60, required=False, allow_blank=True)
    season = serializers.CharField(max_length=40, required=False, allow_blank=True)
    sale_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False
    )
    cost_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    description = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class AddVariantsSerializer(serializers.Serializer):
    variants = VariantRowSerializer(many=True, allow_empty=False)


class VariantUpdateSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=80, required=False)
    barcode = serializers.CharField(max_length=40, required=False)
    sale_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    cost_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    low_stock_level = serializers.DecimalField(max_digits=12, decimal_places=3, required=False)
    is_active = serializers.BooleanField(required=False)


# ------------------------------------------------------------------ labels


class LabelLineSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    copies = serializers.IntegerField(min_value=0, max_value=500, required=False, allow_null=True)


class LabelRequestSerializer(serializers.Serializer):
    lines = LabelLineSerializer(many=True, required=False, default=list)
    products = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)


class LabelRowSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    product_name = serializers.CharField()
    article_no = serializers.CharField()
    size = serializers.CharField(allow_blank=True)
    color = serializers.CharField(allow_blank=True)
    unit = serializers.CharField()
    allow_decimal = serializers.BooleanField()
    price = serializers.DecimalField(max_digits=12, decimal_places=2)
    sku = serializers.CharField(allow_blank=True)
    barcode = serializers.CharField()
    stock = serializers.DecimalField(max_digits=12, decimal_places=3)
    copies = serializers.IntegerField()


class LabelSheetSerializer(serializers.Serializer):
    store_name = serializers.CharField()
    label_mode = serializers.CharField()
    show_sku = serializers.BooleanField()
    lines = LabelRowSerializer(many=True)
