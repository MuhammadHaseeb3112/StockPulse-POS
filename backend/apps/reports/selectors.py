"""
Report queries (docs/BUSINESS_RULES.md §8 "Reports", accrual rule).

- A sale counts on the day the bill is made, even if unpaid. Voided bills never count.
- Udhaar recovered (later payments) is money in, not a sale.
- Every query is filtered by store and by the branches in scope.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, F, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.catalog.selectors import low_stock_variant_ids
from apps.core.money import ZERO, money
from apps.customers.models import Customer, CustomerPayment
from apps.returns.models import Return
from apps.sales.models import Payment, PaymentMethod, Sale, SaleItem, SaleStatus

MONEY_ZERO = Decimal("0.00")
TOP_CATEGORIES = 5
DUE_LIMIT = 20


def _sum(qs, expr) -> Decimal:
    return money(qs.aggregate(v=Coalesce(Sum(expr), MONEY_ZERO))["v"])


def completed_sales(store, branches):
    return Sale.objects.for_store(store).filter(status=SaleStatus.COMPLETED, branch__in=branches)


@dataclass
class DayTotals:
    sales: Decimal = ZERO
    bills: int = 0
    returns: Decimal = ZERO
    returns_count: int = 0
    net_sales: Decimal = ZERO
    received_at_billing: Decimal = ZERO
    udhaar_given: Decimal = ZERO
    udhaar_recovered: Decimal = ZERO
    money_in: Decimal = ZERO
    voided_count: int = 0


def day_totals(store, branches, day: date) -> DayTotals:
    """Totals of one day in the store's time zone."""
    sales = completed_sales(store, branches).filter(created_at__date=day)
    agg = sales.aggregate(
        sales=Coalesce(Sum("total"), MONEY_ZERO),
        bills=Count("id"),
        received=Coalesce(Sum(F("received_total") - F("change_given")), MONEY_ZERO),
    )
    returns = Return.objects.for_store(store).filter(branch__in=branches, created_at__date=day)
    ret = returns.aggregate(total=Coalesce(Sum("refund_total"), MONEY_ZERO), count=Count("id"))
    recovered = _sum(
        CustomerPayment.objects.for_store(store).filter(branch__in=branches, created_at__date=day), "amount"
    )
    t = DayTotals(
        sales=money(agg["sales"]),
        bills=agg["bills"],
        returns=money(ret["total"]),
        returns_count=ret["count"],
        received_at_billing=money(agg["received"]),
        udhaar_recovered=recovered,
        voided_count=Sale.objects.for_store(store)
        .filter(branch__in=branches, status=SaleStatus.VOIDED, created_at__date=day)
        .count(),
    )
    t.net_sales = t.sales - t.returns
    # What was left unpaid on the day's bills (at billing time).
    t.udhaar_given = max(t.sales - t.received_at_billing, ZERO)
    # Real money: vouchers and exchange credit are not new money; change goes back in cash.
    real = _sum(
        Payment.objects.filter(sale__in=sales).exclude(
            method__in=[PaymentMethod.VOUCHER, PaymentMethod.EXCHANGE]
        ),
        "amount",
    )
    change = _sum(sales, "change_given")
    t.money_in = real - change + t.udhaar_recovered
    return t


def daily_series(store, branches, days: int, today: date) -> list[dict]:
    """Sales and returns per day for the last `days` days (oldest first), zero days included."""
    start = today - timedelta(days=days - 1)
    sales = dict(
        completed_sales(store, branches)
        .filter(created_at__date__gte=start, created_at__date__lte=today)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(v=Sum("total"))
        .values_list("day", "v")
    )
    returns = dict(
        Return.objects.for_store(store)
        .filter(branch__in=branches, created_at__date__gte=start, created_at__date__lte=today)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(v=Sum("refund_total"))
        .values_list("day", "v")
    )
    rows = []
    for i in range(days):
        day = start + timedelta(days=i)
        s, r = money(sales.get(day) or ZERO), money(returns.get(day) or ZERO)
        rows.append({"date": day, "sales": s, "returns": r, "net_sales": s - r})
    return rows


def top_categories(store, branches, days: int, today: date) -> list[dict]:
    """Best categories by sales (what customers paid) in the last `days` days."""
    start = today - timedelta(days=days - 1)
    rows = (
        SaleItem.objects.filter(
            sale__store_id=getattr(store, "pk", store),
            sale__status=SaleStatus.COMPLETED,
            sale__branch__in=branches,
            sale__created_at__date__gte=start,
            sale__created_at__date__lte=today,
        )
        .values("variant__product__category_id", "variant__product__category__name")
        .annotate(sales=Sum("line_total"), quantity=Sum("quantity"))
        .order_by("-sales")[:TOP_CATEGORIES]
    )
    return [
        {
            "category": r["variant__product__category_id"],
            "name": r["variant__product__category__name"] or "No category",
            "sales": money(r["sales"]),
            "quantity": r["quantity"],
        }
        for r in rows
    ]


def market_udhaar(store) -> dict:
    """All money customers owe the store (customers belong to the store, not a branch)."""
    owing = Customer.objects.for_store(store).filter(balance__gt=0)
    return {"amount": _sum(owing, "balance"), "customers": owing.count()}


def low_stock_count(store, branches) -> int:
    variant_ids = ProductVariant.objects.for_store(store).filter(product__is_active=True).values("pk")
    return sum(len(low_stock_variant_ids(variant_ids, branch)) for branch in branches)


@dataclass
class DueSummary:
    today_count: int = 0
    today_amount: Decimal = ZERO
    overdue_count: int = 0
    overdue_amount: Decimal = ZERO
    bills: list = field(default_factory=list)


def due_bills(store, branches, today: date) -> DueSummary:
    """Udhaar bills due today or late, oldest due date first (first 20 listed)."""
    qs = completed_sales(store, branches).filter(balance_due__gt=0, due_date__lte=today)
    today_qs, late_qs = qs.filter(due_date=today), qs.filter(due_date__lt=today)
    return DueSummary(
        today_count=today_qs.count(),
        today_amount=_sum(today_qs, "balance_due"),
        overdue_count=late_qs.count(),
        overdue_amount=_sum(late_qs, "balance_due"),
        bills=list(qs.select_related("branch", "cashier").order_by("due_date", "created_at")[:DUE_LIMIT]),
    )


def dashboard(store, branches, days: int = 7) -> dict:
    today = timezone.localdate()
    branches = list(branches)
    return {
        "date": today,
        "today": day_totals(store, branches, today),
        "yesterday": day_totals(store, branches, today - timedelta(days=1)),
        "market_udhaar": market_udhaar(store),
        "low_stock": low_stock_count(store, branches),
        "due": due_bills(store, branches, today),
        "days": days,
        "series": daily_series(store, branches, days, today),
        "top_categories": top_categories(store, branches, days, today),
    }
