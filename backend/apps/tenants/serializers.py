from rest_framework import serializers

from .models import Branch, PaymentAccount, Store

STORE_SETTING_FIELDS = [
    "tax_rate",
    "prices_include_tax",
    "cashier_max_discount_percent",
    "managers_can_see_cost",
    "cashiers_can_give_credit",
    "allow_manual_discount_on_promo",
    "allow_negative_stock",
    "return_days_limit",
    "receipt_header",
    "receipt_footer",
    "label_mode",
    "label_show_sku",
]


class StoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = ["id", "name", "phone", "address", "ntn", "currency", "store_type", *STORE_SETTING_FIELDS]
        # store_type is set by Super Admin only.
        read_only_fields = ["id", "currency", "store_type"]
        extra_kwargs = {"name": {"allow_blank": False}}


class BranchMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ["id", "name", "code"]


class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ["id", "name", "code", "phone", "address", "is_active"]
        read_only_fields = ["id"]
        # Uniqueness of the code is checked in the service (per store).
        validators = []

    def validate_code(self, value):
        value = value.strip().upper()
        if not value.replace("-", "").isalnum():
            raise serializers.ValidationError("Use letters and numbers only, e.g. MAIN or BAZAR2.")
        return value


class PaymentAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentAccount
        fields = ["id", "name", "account_type", "account_number", "is_active"]
        read_only_fields = ["id"]
        validators = []

    def validate_name(self, value):
        value = value.strip()
        store_id = self.context["request"].user.store_id
        qs = PaymentAccount.objects.for_store(store_id).filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An account with this name already exists.")
        return value
