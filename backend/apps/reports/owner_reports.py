"""
Udhaar outstanding, profit, voided bills and stock adjustments reports.

Profit (docs/BUSINESS_RULES.md §12), for a date range:
    Net sales            sales − returns (what customers paid, tax included)
  − Tax                  tax on the sales − tax on the returns
  − Cost of goods sold   cost of items sold − cost of returned items
  = Gross profit         (only lines that have a cost; lines without cost are shown apart)
  − Stock loss           adjustments out (damaged, lost, waste, gift) + damaged returns, at cost
  = Net profit           (expenses come in Phase 2)
Sales count on the bill date, returns and adjustments on their own date (accrual).
"""

from collections import OrderedDict
from datetime import date
from decimal import Decimal

from django.db.models import Case, Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum, Value, When
from django.db.models.functions import Coalesce, TruncDate, TruncMonth

from apps.core.money import ZERO, money
from apps.inventory.models import AdjustReason, MovementType, StockMovement
from apps.returns.models import ItemCondition, ReturnItem
from apps.sales.models import Sale, SaleItem, SaleStatus

D = DecimalField(max_digits=18, decimal_places=4)
DZ = Value(Decimal("0"), output_field=D)
LOSS_REASONS = [
    AdjustReason.DAMAGED,
    AdjustReason.LOST,
    AdjustReason.CUT_PIECE_WASTE,
    AdjustReason.GIFT_PERSONAL,
]
AGING = [
    ("not_due", "Not due yet"),
    ("due_today", "Due today"),
    ("late_1_30", "1–30 days late"),
    ("late_31_60", "31–60 days late"),
    ("late_61_90", "61–90 days late"),
    ("late_90", "Over 90 days late"),
]
ROW_LIMIT = 500


def _m(value) -> Decimal:
    return money(value or ZERO)


# ------------------------------------------------------------------ udhaar


def aging_bucket(due_date, today: date) -> str:
    if due_date is None or due_date > today:
        return "not_due"
    late = (today - due_date).days
    if late == 0:
        return "due_today"
    if late <= 30:
        return "late_1_30"
    if late <= 60:
        return "late_31_60"
    if late <= 90:
        return "late_61_90"
    return "late_90"


def udhaar_outstanding(store, branches, today: date, status: str = "", q: str = "") -> dict:
    """Unpaid bills grouped by customer, oldest due first, with aging totals."""
    bills = (
        Sale.objects.for_store(store)
        .filter(status=SaleStatus.COMPLETED, branch__in=branches, balance_due__gt=0)
        .select_related("branch", "customer")
        .order_by("due_date", "created_at", "id")
    )
    if q:
        bills = bills.filter(
            Q(customer__name__icontains=q)
            | Q(customer__phone__icontains=q)
            | Q(number__icontains=q)
            | Q(customer_name__icontains=q)
            | Q(customer_phone__icontains=q)
        )
    aging = OrderedDict(
        (key, {"key": key, "label": label, "bills": 0, "amount": ZERO}) for key, label in AGING
    )
    customers: OrderedDict = OrderedDict()
    total = ZERO
    count = 0
    for bill in bills:
        bucket = aging_bucket(bill.due_date, today)
        aging[bucket]["bills"] += 1
        aging[bucket]["amount"] += bill.balance_due
        late_status = "overdue" if bucket.startswith("late") else bucket
        if status and status != late_status:
            continue
        count += 1
        total += bill.balance_due
        key = bill.customer_id or f"walk-in-{bill.customer_phone}"
        row = customers.get(key)
        if row is None:
            row = customers[key] = {
                "customer": bill.customer_id,
                "name": bill.customer.name if bill.customer else bill.customer_name,
                "phone": bill.customer.phone if bill.customer else bill.customer_phone,
                "balance": ZERO,
                "bills": [],
                "oldest_due_date": bill.due_date,
                "max_days_late": 0,
            }
        days_late = max(0, (today - bill.due_date).days) if bill.due_date else 0
        row["balance"] += bill.balance_due
        row["max_days_late"] = max(row["max_days_late"], days_late)
        if len(row["bills"]) < 50:
            row["bills"].append(
                {
                    "id": bill.id,
                    "number": bill.number,
                    "created_at": bill.created_at,
                    "branch_code": bill.branch.code,
                    "total": bill.total,
                    "paid_total": bill.paid_total,
                    "balance_due": bill.balance_due,
                    "due_date": bill.due_date,
                    "days_late": days_late,
                }
            )
    rows = sorted(customers.values(), key=lambda r: (-r["max_days_late"], -r["balance"]))
    return {
        "date": today,
        "total": {"amount": total, "bills": count, "customers": len(rows)},
        "aging": list(aging.values()),
        "customers": rows[:ROW_LIMIT],
    }


# ------------------------------------------------------------------ profit

GROUPS = {
    # name: (sale item key, return item key, label field for sale items, label field for return items)
    "day": (TruncDate("sale__created_at"), TruncDate("ret__created_at"), None, None),
    "month": (TruncMonth("sale__created_at"), TruncMonth("ret__created_at"), None, None),
    "branch": (F("sale__branch_id"), F("ret__branch_id"), "sale__branch__name", "ret__branch__name"),
    "category": (
        F("variant__product__category_id"),
        F("sale_item__variant__product__category_id"),
        "variant__product__category__name",
        "sale_item__variant__product__category__name",
    ),
    "brand": (
        F("variant__product__brand_id"),
        F("sale_item__variant__product__brand_id"),
        "variant__product__brand__name",
        "sale_item__variant__product__brand__name",
    ),
    "product": (
        F("variant__product_id"),
        F("sale_item__variant__product_id"),
        "variant__product__name",
        "sale_item__variant__product__name",
    ),
    "cashier": (
        F("sale__cashier_id"),
        F("sale_item__sale__cashier_id"),
        "sale__cashier__username",
        "sale_item__sale__cashier__username",
    ),
    "promotion": (
        F("promotion_id"),
        F("sale_item__promotion_id"),
        "promotion_name",
        "sale_item__promotion_name",
    ),
}
EMPTY_LABELS = {"category": "No category", "brand": "No brand", "promotion": "No promotion"}


def _sold(store, branches, start, end):
    return SaleItem.objects.filter(
        sale__store_id=getattr(store, "pk", store),
        sale__status=SaleStatus.COMPLETED,
        sale__branch__in=branches,
        sale__created_at__date__gte=start,
        sale__created_at__date__lte=end,
    )


def _returned(store, branches, start, end):
    return ReturnItem.objects.filter(
        ret__store_id=getattr(store, "pk", store),
        ret__branch__in=branches,
        ret__created_at__date__gte=start,
        ret__created_at__date__lte=end,
    )


SALE_SUMS = {
    "sales": Coalesce(Sum("line_total"), DZ),
    "tax": Coalesce(Sum("tax_amount"), DZ),
    "costed_revenue": Coalesce(Sum(F("line_total") - F("tax_amount"), filter=Q(unit_cost__isnull=False)), DZ),
    "cost": Coalesce(Sum(ExpressionWrapper(F("unit_cost") * F("quantity"), output_field=D)), DZ),
    "missing_lines": Count("id", filter=Q(unit_cost__isnull=True)),
    "missing_sales": Coalesce(Sum("line_total", filter=Q(unit_cost__isnull=True)), DZ),
}
# Tax inside a refund = refund × line tax / line total.
RETURN_TAX = Case(
    When(
        sale_item__line_total__gt=0,
        then=ExpressionWrapper(
            F("refund_amount") * F("sale_item__tax_amount") / F("sale_item__line_total"), output_field=D
        ),
    ),
    default=DZ,
    output_field=D,
)
RETURN_SUMS = {
    "returns": Coalesce(Sum("refund_amount"), DZ),
    "tax": Coalesce(Sum(RETURN_TAX), DZ),
    "costed_revenue": Coalesce(
        Sum(
            ExpressionWrapper(F("refund_amount") - RETURN_TAX, output_field=D),
            filter=Q(sale_item__unit_cost__isnull=False),
        ),
        DZ,
    ),
    "cost": Coalesce(Sum(ExpressionWrapper(F("sale_item__unit_cost") * F("quantity"), output_field=D)), DZ),
    "damaged_cost": Coalesce(
        Sum(
            ExpressionWrapper(F("sale_item__unit_cost") * F("quantity"), output_field=D),
            filter=Q(condition=ItemCondition.DAMAGED),
        ),
        DZ,
    ),
}


def _profit_row(s: dict, r: dict) -> dict:
    sales, returns = _m(s.get("sales")), _m(r.get("returns"))
    revenue = _m(s.get("costed_revenue")) - _m(r.get("costed_revenue"))
    cogs = _m(s.get("cost")) - _m(r.get("cost"))
    gross = revenue - cogs
    return {
        "sales": sales,
        "returns": returns,
        "net_sales": sales - returns,
        "tax": _m(s.get("tax")) - _m(r.get("tax")),
        "cogs": cogs,
        "gross_profit": gross,
        "margin": (gross / revenue * 100).quantize(Decimal("0.1")) if revenue > 0 else None,
        "missing_cost_lines": s.get("missing_lines") or 0,
    }


def stock_loss(store, branches, start, end) -> dict:
    moves = StockMovement.objects.for_store(store).filter(
        branch__in=branches,
        movement_type=MovementType.ADJUSTMENT,
        created_at__date__gte=start,
        created_at__date__lte=end,
    )
    value = ExpressionWrapper(-F("quantity") * F("unit_cost"), output_field=D)
    loss = moves.filter(reason__in=LOSS_REASONS, quantity__lt=0)
    by_reason = {
        row["reason"]: _m(row["v"])
        for row in loss.values("reason").annotate(v=Coalesce(Sum(value), DZ)).order_by()
    }
    counts = moves.filter(reason__in=[AdjustReason.COUNT_CORRECTION, AdjustReason.FOUND_EXTRA])
    return {
        "adjustments": sum(by_reason.values(), ZERO),
        "by_reason": [
            {"reason": reason, "label": AdjustReason(reason).label, "amount": by_reason[reason]}
            for reason in LOSS_REASONS
            if reason in by_reason
        ],
        "missing_cost_moves": loss.filter(unit_cost__isnull=True).count(),
        # + found more than the system had, − found less (at cost). Not part of the loss line.
        "count_difference": _m(
            counts.aggregate(v=Coalesce(Sum(F("quantity") * F("unit_cost"), output_field=D), DZ))["v"]
        ),
    }


def profit_report(store, branches, start: date, end: date, group_by: str = "") -> dict:
    branches = list(branches)
    sold, returned = _sold(store, branches, start, end), _returned(store, branches, start, end)
    s = sold.aggregate(**SALE_SUMS)
    r = returned.aggregate(**RETURN_SUMS)
    total = _profit_row(s, r)
    loss = stock_loss(store, branches, start, end)
    damaged_returns = _m(r["damaged_cost"])
    total["stock_loss"] = loss["adjustments"] + damaged_returns
    total["net_profit"] = total["gross_profit"] - total["stock_loss"]
    total["missing_cost_sales"] = _m(s["missing_sales"])

    rows = []
    if group_by in GROUPS:
        sale_key, return_key, sale_label, return_label = GROUPS[group_by]
        sale_values = ["k"] + ([sale_label] if sale_label else [])
        return_values = ["k"] + ([return_label] if return_label else [])
        sale_rows = {
            row["k"]: row
            for row in sold.annotate(k=sale_key).values(*sale_values).annotate(**SALE_SUMS).order_by()
        }
        return_rows = {
            row["k"]: row
            for row in returned.annotate(k=return_key)
            .values(*return_values)
            .annotate(**RETURN_SUMS)
            .order_by()
        }
        for key in set(sale_rows) | set(return_rows):
            srow, rrow = sale_rows.get(key, {}), return_rows.get(key, {})
            if group_by in ("day", "month"):
                label = key.strftime("%Y-%m-%d" if group_by == "day" else "%b %Y") if key else ""
            else:
                label = srow.get(sale_label) or rrow.get(return_label) or EMPTY_LABELS.get(group_by, "—")
            rows.append(
                {"key": str(key) if key is not None else "", "label": label, **_profit_row(srow, rrow)}
            )
        if group_by in ("day", "month"):
            rows.sort(key=lambda x: x["key"])
        else:
            rows.sort(key=lambda x: -x["gross_profit"])
    return {
        "from": start,
        "to": end,
        "group_by": group_by,
        "total": total,
        "stock_loss": {**loss, "damaged_returns": damaged_returns},
        "rows": rows[:ROW_LIMIT],
    }


# ------------------------------------------------------------------ voided / adjustments


def voided_bills(store, branches, start, end) -> dict:
    qs = (
        Sale.objects.for_store(store)
        .filter(status=SaleStatus.VOIDED, branch__in=branches)
        .filter(voided_at__date__gte=start, voided_at__date__lte=end)
        .select_related("branch", "cashier", "voided_by")
        .order_by("-voided_at")
    )
    agg = qs.aggregate(count=Count("id"), amount=Coalesce(Sum("total"), Value(Decimal("0.00"))))
    by_user = [
        {"name": row["voided_by__username"], "count": row["c"], "amount": _m(row["a"])}
        for row in qs.values("voided_by__username").annotate(c=Count("id"), a=Sum("total")).order_by("-c")
    ]
    return {
        "from": start,
        "to": end,
        "total": {"count": agg["count"], "amount": _m(agg["amount"])},
        "by_user": by_user,
        "bills": [
            {
                "id": b.id,
                "number": b.number,
                "branch_code": b.branch.code,
                "created_at": b.created_at,
                "voided_at": b.voided_at,
                "cashier_name": b.cashier.full_name,
                "voided_by_name": b.voided_by.full_name if b.voided_by else "",
                "customer_name": b.customer_name,
                "total": b.total,
                "void_reason": b.void_reason,
                "minutes_after": int((b.voided_at - b.created_at).total_seconds() // 60)
                if b.voided_at
                else None,
            }
            for b in qs[:ROW_LIMIT]
        ],
    }


def adjustments(store, branches, start, end, reason: str = "") -> dict:
    qs = (
        StockMovement.objects.for_store(store)
        .filter(branch__in=branches, movement_type=MovementType.ADJUSTMENT)
        .filter(created_at__date__gte=start, created_at__date__lte=end)
        .select_related("variant__product__unit", "branch", "user")
        .order_by("-created_at", "-id")
    )
    if reason:
        qs = qs.filter(reason=reason)
    value = ExpressionWrapper(F("quantity") * F("unit_cost"), output_field=D)
    by_reason = [
        {
            "reason": row["reason"],
            "label": AdjustReason(row["reason"]).label
            if row["reason"] in AdjustReason.values
            else row["reason"],
            "count": row["c"],
            "value": _m(row["v"]),
        }
        for row in qs.values("reason").annotate(c=Count("id"), v=Coalesce(Sum(value), DZ)).order_by("reason")
    ]
    agg = qs.aggregate(c=Count("id"), v=Coalesce(Sum(value), DZ), last=Max("created_at"))
    return {
        "from": start,
        "to": end,
        "total": {
            "count": agg["c"],
            "value": _m(agg["v"]),
            "missing_cost": qs.filter(unit_cost__isnull=True).count(),
        },
        "by_reason": by_reason,
        "rows": [
            {
                "id": m.id,
                "created_at": m.created_at,
                "branch_code": m.branch.code,
                "product_name": m.variant.product.name,
                "sku": m.variant.sku,
                "size": m.variant.size,
                "color": m.variant.color,
                "unit": m.variant.product.unit.short_name,
                "quantity": m.quantity,
                "unit_cost": m.unit_cost,
                "value": money(m.quantity * m.unit_cost) if m.unit_cost is not None else None,
                "reason": m.reason,
                "note": m.note,
                "user_name": m.user.full_name if m.user else "",
            }
            for m in qs[:ROW_LIMIT]
        ],
    }
