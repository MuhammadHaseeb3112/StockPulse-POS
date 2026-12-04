from decimal import Decimal

from rest_framework import serializers

from apps.catalog.serializers import CostHidingMixin

from .models import AdjustReason, StockMovement


class StockLineSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    unit_cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )


class ReceiveSerializer(serializers.Serializer):
    lines = StockLineSerializer(many=True, allow_empty=False)
    reference = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class AdjustSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    reason = serializers.ChoiceField(choices=AdjustReason.choices)
    quantity_change = serializers.DecimalField(
        max_digits=12, decimal_places=3, required=False, allow_null=True
    )
    counted = serializers.DecimalField(max_digits=12, decimal_places=3, required=False, allow_null=True)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class TransferLineSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))


class TransferSerializer(serializers.Serializer):
    to_branch = serializers.IntegerField()
    lines = TransferLineSerializer(many=True, allow_empty=False)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class MovementSerializer(CostHidingMixin, serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    product_name = serializers.CharField(source="variant.product.name", read_only=True)
    size = serializers.CharField(source="variant.size", read_only=True)
    color = serializers.CharField(source="variant.color", read_only=True)
    unit = serializers.CharField(source="variant.product.unit.short_name", read_only=True)
    branch_code = serializers.CharField(source="branch.code", read_only=True)
    user_name = serializers.SerializerMethodField()
    cost_price = serializers.DecimalField(source="unit_cost", max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "created_at",
            "variant",
            "sku",
            "product_name",
            "size",
            "color",
            "unit",
            "branch",
            "branch_code",
            "movement_type",
            "reason",
            "quantity",
            "balance_after",
            "cost_price",
            "reference",
            "note",
            "user_name",
        ]

    def get_user_name(self, movement) -> str:
        return movement.user.get_full_name() or movement.user.username if movement.user else ""
