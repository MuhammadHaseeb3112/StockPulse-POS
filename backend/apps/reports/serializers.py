from rest_framework import serializers

from apps.sales.serializers import SaleListSerializer

MONEY = {"max_digits": 14, "decimal_places": 2}
QTY = {"max_digits": 14, "decimal_places": 3}


class DayTotalsSerializer(serializers.Serializer):
    sales = serializers.DecimalField(**MONEY, help_text="Bills of the day (accrual), voided not counted.")
    bills = serializers.IntegerField()
    returns = serializers.DecimalField(**MONEY)
    returns_count = serializers.IntegerField()
    net_sales = serializers.DecimalField(**MONEY, help_text="sales − returns")
    received_at_billing = serializers.DecimalField(**MONEY)
    udhaar_given = serializers.DecimalField(**MONEY, help_text="Left unpaid on the day's bills.")
    udhaar_recovered = serializers.DecimalField(**MONEY, help_text="Later payments (money in, not sales).")
    money_in = serializers.DecimalField(
        **MONEY,
        help_text="Payments at billing (not vouchers or exchange) − change + udhaar recovered.",
    )
    voided_count = serializers.IntegerField()


class MarketUdhaarSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**MONEY)
    customers = serializers.IntegerField()


class DueSerializer(serializers.Serializer):
    today_count = serializers.IntegerField()
    today_amount = serializers.DecimalField(**MONEY)
    overdue_count = serializers.IntegerField()
    overdue_amount = serializers.DecimalField(**MONEY)
    bills = SaleListSerializer(many=True)


class SeriesRowSerializer(serializers.Serializer):
    date = serializers.DateField()
    sales = serializers.DecimalField(**MONEY)
    returns = serializers.DecimalField(**MONEY)
    net_sales = serializers.DecimalField(**MONEY)


class CategoryRowSerializer(serializers.Serializer):
    category = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()
    sales = serializers.DecimalField(**MONEY)
    quantity = serializers.DecimalField(**QTY)


class DashboardSerializer(serializers.Serializer):
    date = serializers.DateField()
    scope = serializers.CharField(help_text='"branch" or "all"')
    branches = serializers.ListField(child=serializers.DictField())
    today = DayTotalsSerializer()
    yesterday = DayTotalsSerializer()
    market_udhaar = MarketUdhaarSerializer()
    low_stock = serializers.IntegerField(help_text="Items at or below their low-stock level (per branch).")
    due = DueSerializer()
    days = serializers.IntegerField()
    series = SeriesRowSerializer(many=True)
    top_categories = CategoryRowSerializer(many=True)
    profit = serializers.SerializerMethodField(help_text="Owner only (else null): today's profit.")

    def get_profit(self, data) -> dict | None:
        profit = data.get("profit")
        if profit is None:
            return None
        return {
            "gross_profit": str(profit["gross_profit"]),
            "net_profit": str(profit["net_profit"]),
            "margin": None if profit["margin"] is None else str(profit["margin"]),
            "missing_cost_lines": profit["missing_cost_lines"],
        }


class MethodRowSerializer(serializers.Serializer):
    method = serializers.CharField()
    label = serializers.CharField()
    at_billing = serializers.DecimalField(**MONEY)
    recovered = serializers.DecimalField(**MONEY, help_text="Udhaar payments received this day.")
    change = serializers.DecimalField(**MONEY, help_text="Cash only: change given back.")
    refunds = serializers.DecimalField(**MONEY, help_text="Return payouts by this method.")
    net = serializers.DecimalField(**MONEY)


class AccountRowSerializer(serializers.Serializer):
    account = serializers.IntegerField()
    name = serializers.CharField()
    account_type = serializers.CharField()
    at_billing = serializers.DecimalField(**MONEY)
    recovered = serializers.DecimalField(**MONEY)
    refunds = serializers.DecimalField(**MONEY)
    net = serializers.DecimalField(**MONEY)


class CashSerializer(serializers.Serializer):
    at_billing = serializers.DecimalField(**MONEY)
    recovered = serializers.DecimalField(**MONEY)
    change_given = serializers.DecimalField(**MONEY)
    refunds = serializers.DecimalField(**MONEY)
    expected = serializers.DecimalField(**MONEY, help_text="Cash that should be in the drawer.")


class VoucherSumSerializer(serializers.Serializer):
    issued = serializers.DecimalField(**MONEY)
    spent = serializers.DecimalField(**MONEY)


class DiscountSumSerializer(serializers.Serializer):
    promotion = serializers.DecimalField(**MONEY)
    manual = serializers.DecimalField(**MONEY)
    tax = serializers.DecimalField(**MONEY)


class CashierRowSerializer(serializers.Serializer):
    cashier = serializers.IntegerField()
    name = serializers.CharField()
    bills = serializers.IntegerField()
    sales = serializers.DecimalField(**MONEY)
    cash_in = serializers.DecimalField(**MONEY, help_text="Cash taken on their bills − change.")


class DailyReportSerializer(serializers.Serializer):
    date = serializers.DateField()
    scope = serializers.CharField()
    branches = serializers.ListField(child=serializers.DictField())
    summary = DayTotalsSerializer()
    methods = MethodRowSerializer(many=True)
    accounts = AccountRowSerializer(many=True)
    cash = CashSerializer()
    vouchers = VoucherSumSerializer()
    exchange_credit = serializers.DecimalField(**MONEY)
    discounts = DiscountSumSerializer()
    cashiers = CashierRowSerializer(many=True)


# ---------------------------------------------------------------- udhaar


class UdhaarBillSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()
    created_at = serializers.DateTimeField()
    branch_code = serializers.CharField()
    total = serializers.DecimalField(**MONEY)
    paid_total = serializers.DecimalField(**MONEY)
    balance_due = serializers.DecimalField(**MONEY)
    due_date = serializers.DateField(allow_null=True)
    days_late = serializers.IntegerField()


class UdhaarCustomerSerializer(serializers.Serializer):
    customer = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()
    phone = serializers.CharField()
    balance = serializers.DecimalField(**MONEY)
    oldest_due_date = serializers.DateField(allow_null=True)
    max_days_late = serializers.IntegerField()
    bills = UdhaarBillSerializer(many=True)


class AgingRowSerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    bills = serializers.IntegerField()
    amount = serializers.DecimalField(**MONEY)


class UdhaarTotalSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**MONEY)
    bills = serializers.IntegerField()
    customers = serializers.IntegerField()


class UdhaarReportSerializer(serializers.Serializer):
    date = serializers.DateField()
    scope = serializers.CharField()
    branches = serializers.ListField(child=serializers.DictField())
    total = UdhaarTotalSerializer()
    aging = AgingRowSerializer(many=True)
    customers = UdhaarCustomerSerializer(many=True)


# ---------------------------------------------------------------- profit


class ProfitRowSerializer(serializers.Serializer):
    sales = serializers.DecimalField(**MONEY)
    returns = serializers.DecimalField(**MONEY)
    net_sales = serializers.DecimalField(**MONEY)
    tax = serializers.DecimalField(**MONEY)
    cogs = serializers.DecimalField(**MONEY, help_text="Cost of goods sold (lines with a cost).")
    gross_profit = serializers.DecimalField(**MONEY)
    margin = serializers.DecimalField(
        max_digits=7, decimal_places=1, allow_null=True, help_text="% of revenue"
    )
    missing_cost_lines = serializers.IntegerField()


class ProfitGroupRowSerializer(ProfitRowSerializer):
    key = serializers.CharField()
    label = serializers.CharField()


class ProfitTotalSerializer(ProfitRowSerializer):
    stock_loss = serializers.DecimalField(**MONEY)
    net_profit = serializers.DecimalField(**MONEY)
    missing_cost_sales = serializers.DecimalField(
        **MONEY, help_text="Sales of lines without cost (not in profit)."
    )


class LossReasonSerializer(serializers.Serializer):
    reason = serializers.CharField()
    label = serializers.CharField()
    amount = serializers.DecimalField(**MONEY)


class StockLossSerializer(serializers.Serializer):
    adjustments = serializers.DecimalField(**MONEY)
    by_reason = LossReasonSerializer(many=True)
    damaged_returns = serializers.DecimalField(**MONEY)
    missing_cost_moves = serializers.IntegerField()
    count_difference = serializers.DecimalField(
        **MONEY, help_text="Count corrections at cost (+ found, − missing)."
    )


class ProfitReportSerializer(serializers.Serializer):
    scope = serializers.CharField()
    branches = serializers.ListField(child=serializers.DictField())
    total = ProfitTotalSerializer()
    stock_loss = StockLossSerializer()
    group_by = serializers.CharField(allow_blank=True)
    rows = ProfitGroupRowSerializer(many=True)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["from"] = instance["from"].isoformat()
        data["to"] = instance["to"].isoformat()
        return data


# ---------------------------------------------------------------- voided / adjustments


class VoidedBillSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()
    branch_code = serializers.CharField()
    created_at = serializers.DateTimeField()
    voided_at = serializers.DateTimeField()
    cashier_name = serializers.CharField()
    voided_by_name = serializers.CharField()
    customer_name = serializers.CharField()
    total = serializers.DecimalField(**MONEY)
    void_reason = serializers.CharField()
    minutes_after = serializers.IntegerField(
        allow_null=True, help_text="Minutes between the bill and the void."
    )


class CountAmountSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    amount = serializers.DecimalField(**MONEY)


class VoidByUserSerializer(CountAmountSerializer):
    name = serializers.CharField()


class VoidedReportSerializer(serializers.Serializer):
    scope = serializers.CharField()
    branches = serializers.ListField(child=serializers.DictField())
    total = CountAmountSerializer()
    by_user = VoidByUserSerializer(many=True)
    bills = VoidedBillSerializer(many=True)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["from"] = instance["from"].isoformat()
        data["to"] = instance["to"].isoformat()
        return data


class AdjustmentRowSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    branch_code = serializers.CharField()
    product_name = serializers.CharField()
    sku = serializers.CharField()
    size = serializers.CharField()
    color = serializers.CharField()
    unit = serializers.CharField()
    quantity = serializers.DecimalField(**QTY)
    unit_cost = serializers.DecimalField(**MONEY, allow_null=True)
    value = serializers.DecimalField(**MONEY, allow_null=True, help_text="quantity × cost (− = stock out)")
    reason = serializers.CharField()
    note = serializers.CharField()
    user_name = serializers.CharField()


class AdjustReasonRowSerializer(serializers.Serializer):
    reason = serializers.CharField()
    label = serializers.CharField()
    count = serializers.IntegerField()
    value = serializers.DecimalField(**MONEY)


class AdjustTotalSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    value = serializers.DecimalField(**MONEY)
    missing_cost = serializers.IntegerField()


class AdjustmentsReportSerializer(serializers.Serializer):
    scope = serializers.CharField()
    branches = serializers.ListField(child=serializers.DictField())
    total = AdjustTotalSerializer()
    by_reason = AdjustReasonRowSerializer(many=True)
    rows = AdjustmentRowSerializer(many=True)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["from"] = instance["from"].isoformat()
        data["to"] = instance["to"].isoformat()
        return data
