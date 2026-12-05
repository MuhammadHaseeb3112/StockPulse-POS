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
