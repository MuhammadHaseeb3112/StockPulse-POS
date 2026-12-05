from rest_framework import serializers

from apps.core.fields import PlainDecimalField
from apps.sales.serializers import SaleCreateSerializer

from .models import ItemCondition, RefundMethod, Return, ReturnItem, StoreCreditVoucher

QTY = {"max_digits": 12, "decimal_places": 3}
MONEY = {"max_digits": 12, "decimal_places": 2}


class ReturnLineInSerializer(serializers.Serializer):
    sale_item = serializers.IntegerField()
    quantity = PlainDecimalField(**QTY)
    condition = serializers.ChoiceField(choices=ItemCondition.choices, default=ItemCondition.RESTOCK)


class ReturnPreviewInSerializer(serializers.Serializer):
    sale = serializers.IntegerField()
    items = ReturnLineInSerializer(many=True)


class ReturnCreateSerializer(ReturnPreviewInSerializer):
    refund_method = serializers.ChoiceField(
        choices=RefundMethod.choices, required=False, allow_blank=True, default=""
    )
    refund_account = serializers.IntegerField(required=False, allow_null=True)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class NewSaleSerializer(SaleCreateSerializer):
    pass


class ExchangeSerializer(ReturnCreateSerializer):
    new_sale = NewSaleSerializer()


class PreviewLineSerializer(serializers.Serializer):
    sale_item = serializers.IntegerField(source="sale_item.id")
    quantity = PlainDecimalField(**QTY)
    refund_amount = PlainDecimalField(**MONEY)
    condition = serializers.CharField()


class ReturnPreviewSerializer(serializers.Serializer):
    lines = PreviewLineSerializer(many=True)
    refund_total = PlainDecimalField(**MONEY)
    udhaar_reduced = PlainDecimalField(**MONEY)
    available = PlainDecimalField(**MONEY)
    late = serializers.BooleanField()


class ReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="sale_item.product_name", read_only=True)
    size = serializers.CharField(source="sale_item.size", read_only=True)
    color = serializers.CharField(source="sale_item.color", read_only=True)
    sku = serializers.CharField(source="sale_item.sku", read_only=True)
    unit_short = serializers.CharField(source="sale_item.unit_short", read_only=True)

    class Meta:
        model = ReturnItem
        fields = [
            "id",
            "sale_item",
            "product_name",
            "size",
            "color",
            "sku",
            "unit_short",
            "quantity",
            "refund_amount",
            "condition",
        ]


class VoucherSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", default="", read_only=True)

    class Meta:
        model = StoreCreditVoucher
        fields = [
            "id",
            "code",
            "customer",
            "customer_name",
            "amount",
            "balance",
            "expires_at",
            "is_active",
            "created_at",
        ]


class ReturnSerializer(serializers.ModelSerializer):
    sale_number = serializers.CharField(source="sale.number", read_only=True)
    customer_name = serializers.CharField(source="sale.customer_name", read_only=True)
    customer_phone = serializers.CharField(source="sale.customer_phone", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    refund_account_name = serializers.CharField(source="refund_account.name", default="", read_only=True)
    exchange_sale_number = serializers.CharField(source="exchange_sale.number", default="", read_only=True)
    voucher = VoucherSerializer(read_only=True)
    items = ReturnItemSerializer(many=True, read_only=True)

    class Meta:
        model = Return
        fields = [
            "id",
            "number",
            "created_at",
            "sale",
            "sale_number",
            "customer_name",
            "customer_phone",
            "branch_name",
            "user_name",
            "refund_total",
            "udhaar_reduced",
            "exchange_credit",
            "payout",
            "refund_method",
            "refund_account",
            "refund_account_name",
            "voucher",
            "exchange_sale",
            "exchange_sale_number",
            "reason",
            "late_approved",
            "items",
        ]
