from django.utils import timezone
from rest_framework import serializers

from apps.core.fields import PlainDecimalField

from .models import Promotion, PromotionTarget, PromoType

MONEY = {"max_digits": 12, "decimal_places": 2}


# ---------------------------------------------------------------- input


class TargetInSerializer(serializers.Serializer):
    category = serializers.IntegerField(required=False, allow_null=True)
    brand = serializers.IntegerField(required=False, allow_null=True)
    product = serializers.IntegerField(required=False, allow_null=True)
    variant = serializers.IntegerField(required=False, allow_null=True)
    size = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    color = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")


class PromotionInSerializer(serializers.Serializer):
    """Create: all fields. Change (PATCH): any of them; `targets` / `branches` replace the old rows."""

    name = serializers.CharField(max_length=120)
    promo_type = serializers.ChoiceField(choices=PromoType.choices)
    value = PlainDecimalField(**MONEY)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    all_branches = serializers.BooleanField(required=False, default=True)
    branches = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)
    is_active = serializers.BooleanField(required=False, default=True)
    targets = TargetInSerializer(many=True)


# ---------------------------------------------------------------- output


class TargetSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", default="", read_only=True)
    brand_name = serializers.CharField(source="brand.name", default="", read_only=True)
    product_name = serializers.CharField(source="product.name", default="", read_only=True)
    article_no = serializers.SerializerMethodField()
    variant_sku = serializers.CharField(source="variant.sku", default="", read_only=True)
    label = serializers.SerializerMethodField(help_text='Readable text, e.g. "Shirts · Orange".')

    class Meta:
        model = PromotionTarget
        fields = [
            "id",
            "category",
            "category_name",
            "brand",
            "brand_name",
            "product",
            "product_name",
            "article_no",
            "variant",
            "variant_sku",
            "size",
            "color",
            "label",
        ]

    def get_article_no(self, target):
        product = target.product or (target.variant.product if target.variant_id else None)
        return product.article_no if product else ""

    def get_label(self, target):
        parts = []
        if target.category_id:
            parts.append(target.category.name)
        if target.brand_id:
            parts.append(target.brand.name)
        if target.product_id:
            parts.append(f"{target.product.article_no} {target.product.name}".strip())
        if target.variant_id:
            parts.append(target.variant.sku)
        if target.size:
            parts.append(f"Size {target.size}")
        if target.color:
            parts.append(target.color)
        return " · ".join(parts)


class BranchMiniSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    code = serializers.CharField()


class PromotionSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField(help_text="off, upcoming, running or ended (now).")
    branches = serializers.SerializerMethodField()
    targets = TargetSerializer(many=True, read_only=True)

    class Meta:
        model = Promotion
        fields = [
            "id",
            "name",
            "promo_type",
            "value",
            "starts_at",
            "ends_at",
            "all_branches",
            "branches",
            "is_active",
            "status",
            "targets",
            "created_at",
            "updated_at",
        ]

    def get_status(self, promotion) -> str:
        return promotion.status_at(timezone.now())

    def get_branches(self, promotion) -> list[dict]:
        if promotion.all_branches:
            return []
        return BranchMiniSerializer([link.branch for link in promotion.branch_links.all()], many=True).data


class PromoMiniSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    promo_type = serializers.CharField()
    value = PlainDecimalField(**MONEY)
    ends_at = serializers.DateTimeField()


class PreviewSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    sku = serializers.CharField()
    product_name = serializers.CharField()
    size = serializers.CharField()
    color = serializers.CharField()
    list_price = PlainDecimalField(**MONEY)
    discount = PlainDecimalField(**MONEY, help_text="Per unit.")
    price = PlainDecimalField(**MONEY, help_text="Per unit, after the promotion.")
    promotion = PromoMiniSerializer(allow_null=True)


class MatchesSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    items = PreviewSerializer(many=True)
