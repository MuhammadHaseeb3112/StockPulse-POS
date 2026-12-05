from rest_framework import serializers

from .models import HeldSale, Payment, PaymentMethod, Sale, SaleItem

QTY = {"max_digits": 12, "decimal_places": 3}
MONEY = {"max_digits": 12, "decimal_places": 2}


# ---------------------------------------------------------------- input


class CartLineSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    quantity = serializers.DecimalField(**QTY, min_value=0)
    manual_discount = serializers.DecimalField(**MONEY, min_value=0, required=False, default="0")


class QuoteSerializer(serializers.Serializer):
    items = CartLineSerializer(many=True)
    bill_discount = serializers.DecimalField(**MONEY, min_value=0, required=False, default="0")


TILL_METHODS = [c for c in PaymentMethod.choices if c[0] != PaymentMethod.EXCHANGE]


class PaymentInSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=TILL_METHODS)
    voucher_code = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    account = serializers.IntegerField(required=False, allow_null=True)
    amount = serializers.DecimalField(**MONEY)
    reference = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")


class SaleCreateSerializer(QuoteSerializer):
    uuid = serializers.UUIDField()
    payments = PaymentInSerializer(many=True, required=False, default=list)
    change_confirmed = serializers.BooleanField(required=False, default=False)
    customer = serializers.IntegerField(required=False, allow_null=True)
    customer_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    customer_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    due_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class VoidSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


# ---------------------------------------------------------------- output


class QuoteLineSerializer(serializers.Serializer):
    variant = serializers.IntegerField(source="variant.id")
    quantity = serializers.DecimalField(**QTY)
    list_price = serializers.DecimalField(**MONEY)
    gross = serializers.DecimalField(**MONEY)
    promotion = serializers.IntegerField(source="promotion.id", allow_null=True, default=None)
    promotion_name = serializers.CharField()
    promotion_discount = serializers.DecimalField(**MONEY)
    manual_discount = serializers.DecimalField(**MONEY)
    tax_amount = serializers.DecimalField(**MONEY)
    line_total = serializers.DecimalField(**MONEY)


class QuoteResultSerializer(serializers.Serializer):
    lines = QuoteLineSerializer(many=True)
    subtotal = serializers.DecimalField(**MONEY)
    promotion_discount = serializers.DecimalField(**MONEY)
    manual_discount = serializers.DecimalField(**MONEY)
    discount_total = serializers.DecimalField(**MONEY)
    tax_total = serializers.DecimalField(**MONEY)
    total = serializers.DecimalField(**MONEY)


class SaleItemSerializer(serializers.ModelSerializer):
    allow_decimal = serializers.BooleanField(source="variant.product.unit.allow_decimal", read_only=True)

    class Meta:
        model = SaleItem
        fields = [
            "id",
            "variant",
            "product_name",
            "article_no",
            "size",
            "color",
            "sku",
            "barcode",
            "unit_short",
            "allow_decimal",
            "quantity",
            "list_price",
            "promotion",
            "promotion_name",
            "promotion_discount",
            "manual_discount",
            "tax_amount",
            "line_total",
            "returned_quantity",
        ]


class PaymentOutSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source="account.name", default="", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "method", "account", "account_name", "amount", "reference"]


class SaleListSerializer(serializers.ModelSerializer):
    cashier_name = serializers.CharField(source="cashier.full_name", read_only=True)
    branch_code = serializers.CharField(source="branch.code", read_only=True)

    class Meta:
        model = Sale
        fields = [
            "id",
            "number",
            "created_at",
            "branch",
            "branch_code",
            "cashier_name",
            "customer",
            "customer_name",
            "customer_phone",
            "status",
            "total",
            "paid_total",
            "balance_due",
            "payment_status",
            "due_date",
        ]


class SaleSerializer(SaleListSerializer):
    items = SaleItemSerializer(many=True, read_only=True)
    payments = PaymentOutSerializer(many=True, read_only=True)
    later_payments = serializers.SerializerMethodField()
    returns = serializers.SerializerMethodField()
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    voided_by_name = serializers.CharField(source="voided_by.full_name", default="", read_only=True)

    class Meta(SaleListSerializer.Meta):
        fields = [
            *SaleListSerializer.Meta.fields,
            "uuid",
            "branch_name",
            "subtotal",
            "promotion_discount",
            "manual_discount",
            "discount_total",
            "tax_total",
            "received_total",
            "change_given",
            "returned_total",
            "note",
            "items",
            "payments",
            "later_payments",
            "returns",
            "voided_at",
            "voided_by_name",
            "void_reason",
        ]

    def get_later_payments(self, sale) -> list[dict]:
        return [
            {
                "number": a.customer_payment.number,
                "created_at": a.customer_payment.created_at,
                "method": a.customer_payment.method,
                "amount": f"{a.amount:.2f}",
            }
            for a in sale.allocations.select_related("customer_payment").order_by("id")
        ]

    def get_returns(self, sale) -> list[dict]:
        return [
            {
                "id": r.id,
                "number": r.number,
                "created_at": r.created_at,
                "refund_total": f"{r.refund_total:.2f}",
            }
            for r in sale.returns.order_by("id")
        ]


class HeldSaleSerializer(serializers.ModelSerializer):
    cashier_name = serializers.CharField(source="cashier.full_name", read_only=True)

    class Meta:
        model = HeldSale
        fields = ["id", "label", "cart", "cashier_name", "created_at"]
        read_only_fields = ["id", "cashier_name", "created_at"]
