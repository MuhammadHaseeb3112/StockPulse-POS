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
from apps.returns.models import RefundMethod, Return
from apps.sales.models import Payment, PaymentMethod, Sale, SaleItem, SaleStatus
from apps.tenants.models import PaymentAccount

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


# ---------------------------------------------------------------- daily report

METHOD_ORDER = [m.value for m in PaymentMethod]
METHOD_LABELS = dict(PaymentMethod.choices)


def _by(qs, key, value="amount") -> dict:
    return {row[key]: money(row["v"]) for row in qs.values(key).annotate(v=Sum(value)).order_by()}


def daily_report(store, branches, day: date) -> dict:
    """
    One day of money: per method, per account and the cash that should be in the drawer.

    expected cash = cash at billing + cash udhaar recovered − change given − cash refunds
    (cash expenses come in Phase 2). Voided bills are left out: their money went back.
    """
    branches = list(branches)
    sales = completed_sales(store, branches).filter(created_at__date=day)
    payments = Payment.objects.filter(sale__in=sales)
    recovered = CustomerPayment.objects.for_store(store).filter(branch__in=branches, created_at__date=day)
    returns = Return.objects.for_store(store).filter(branch__in=branches, created_at__date=day, payout__gt=0)
    change = _sum(sales, "change_given")

    # Refunds paid out: cash, or from an account (its type is the method). Vouchers are not money out.
    refunds = {PaymentMethod.CASH.value: _sum(returns.filter(refund_method=RefundMethod.CASH), "payout")}
    for account_type, amount in _by(
        returns.filter(refund_method=RefundMethod.ACCOUNT), "refund_account__account_type", "payout"
    ).items():
        refunds[account_type] = refunds.get(account_type, ZERO) + amount

    at_billing = _by(payments, "method")
    later = _by(recovered, "method")
    methods = []
    for method in METHOD_ORDER + sorted((set(at_billing) | set(later)) - set(METHOD_ORDER)):
        row = {
            "method": method,
            "label": METHOD_LABELS.get(method, method.title()),
            "at_billing": at_billing.get(method, ZERO),
            "recovered": later.get(method, ZERO),
            "change": change if method == PaymentMethod.CASH else ZERO,
            "refunds": refunds.get(method, ZERO),
        }
        row["net"] = row["at_billing"] + row["recovered"] - row["change"] - row["refunds"]
        if (
            any(row[k] for k in ("at_billing", "recovered", "change", "refunds"))
            or method == PaymentMethod.CASH
        ):
            methods.append(row)

    acc_billing = _by(payments.filter(account__isnull=False), "account_id")
    acc_later = _by(recovered.filter(account__isnull=False), "account_id")
    acc_refunds = _by(returns.filter(refund_method=RefundMethod.ACCOUNT), "refund_account_id", "payout")
    account_ids = set(acc_billing) | set(acc_later) | set(acc_refunds)
    accounts = []
    for account in PaymentAccount.objects.for_store(store).filter(pk__in=account_ids).order_by("name"):
        row = {
            "account": account.id,
            "name": account.name,
            "account_type": account.account_type,
            "at_billing": acc_billing.get(account.id, ZERO),
            "recovered": acc_later.get(account.id, ZERO),
            "refunds": acc_refunds.get(account.id, ZERO),
        }
        row["net"] = row["at_billing"] + row["recovered"] - row["refunds"]
        accounts.append(row)

    cash = next(m for m in methods if m["method"] == PaymentMethod.CASH)
    discounts = sales.aggregate(
        promotion=Coalesce(Sum("promotion_discount"), MONEY_ZERO),
        manual=Coalesce(Sum("manual_discount"), MONEY_ZERO),
        tax=Coalesce(Sum("tax_total"), MONEY_ZERO),
    )

    cash_by_cashier = _by(payments.filter(method=PaymentMethod.CASH), "sale__cashier_id")
    cashiers = []
    for row in (
        sales.values("cashier_id", "cashier__first_name", "cashier__last_name", "cashier__username")
        .annotate(bills=Count("id"), total=Sum("total"), change=Sum("change_given"))
        .order_by("-total")
    ):
        name = f"{row['cashier__first_name']} {row['cashier__last_name']}".strip() or row["cashier__username"]
        cashiers.append(
            {
                "cashier": row["cashier_id"],
                "name": name,
                "bills": row["bills"],
                "sales": money(row["total"]),
                "cash_in": cash_by_cashier.get(row["cashier_id"], ZERO) - money(row["change"]),
            }
        )

    return {
        "date": day,
        "summary": day_totals(store, branches, day),
        "methods": methods,
        "accounts": accounts,
        "cash": {
            "at_billing": cash["at_billing"],
            "recovered": cash["recovered"],
            "change_given": cash["change"],
            "refunds": cash["refunds"],
            "expected": cash["net"],
        },
        "vouchers": {
            "issued": _sum(returns.filter(refund_method=RefundMethod.VOUCHER), "payout"),
            "spent": at_billing.get(PaymentMethod.VOUCHER, ZERO),
        },
        "exchange_credit": at_billing.get(PaymentMethod.EXCHANGE, ZERO),
        "discounts": {k: money(v) for k, v in discounts.items()},
        "cashiers": cashiers,
    }
