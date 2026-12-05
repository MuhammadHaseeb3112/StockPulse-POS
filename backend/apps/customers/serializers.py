from rest_framework import serializers

from apps.core.fields import PlainDecimalField
from apps.tenants.models import PaymentAccountType

from .models import Customer, CustomerLedgerEntry, CustomerPayment

MAX_SLIP_BYTES = 5 * 1024 * 1024


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "phone",
            "address",
            "notes",
            "credit_limit",
            "balance",
            "total_spent",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "balance", "total_spent", "created_at"]
        extra_kwargs = {"phone": {"validators": []}}


class LedgerEntrySerializer(serializers.ModelSerializer):
    sale_number = serializers.CharField(source="sale.number", default="", read_only=True)
    payment_number = serializers.CharField(source="customer_payment.number", default="", read_only=True)
    user_name = serializers.CharField(source="user.full_name", default="", read_only=True)

    class Meta:
        model = CustomerLedgerEntry
        fields = [
            "id",
            "entry_type",
            "amount",
            "balance_after",
            "sale",
            "sale_number",
            "customer_payment",
            "payment_number",
            "note",
            "user_name",
            "created_at",
        ]


class ReceivePaymentSerializer(serializers.Serializer):
    amount = PlainDecimalField(max_digits=12, decimal_places=2)
    method = serializers.ChoiceField(choices=PaymentAccountType.choices)
    account = serializers.IntegerField(required=False, allow_null=True)
    reference = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    sale = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    slip = serializers.FileField(required=False, allow_null=True)

    def validate_slip(self, slip):
        if slip and slip.size > MAX_SLIP_BYTES:
            raise serializers.ValidationError("Slip photo must be 5 MB or less.")
        return slip


class CustomerPaymentSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source="account.name", default="", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    allocations = serializers.SerializerMethodField()

    class Meta:
        model = CustomerPayment
        fields = [
            "id",
            "number",
            "customer",
            "customer_name",
            "amount",
            "method",
            "account",
            "account_name",
            "reference",
            "slip",
            "note",
            "user_name",
            "created_at",
            "allocations",
        ]

    def get_allocations(self, payment) -> list[dict]:
        return [
            {"sale": a.sale_id, "sale_number": a.sale.number, "amount": f"{a.amount:.2f}"}
            for a in payment.allocations.select_related("sale").order_by("id")
        ]
