"""
Returns and exchanges (docs/BUSINESS_RULES.md §9).

- Refund = what the customer actually paid for the returned units (after promotions and discounts).
- A bill with udhaar left: the refund first reduces that udhaar.
- The rest is given back by cash, to an account, or as a store credit voucher.
- Exchange = a return and a new bill in one step; the return's value pays the new bill first.
"""

import secrets
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from apps.core.exceptions import BusinessError
from apps.core.money import ZERO, money, qty
from apps.core.roles import Role, role_at_least
from apps.customers.models import LedgerEntryType
from apps.customers.services import add_spent, post_ledger
from apps.inventory.models import MovementType
from apps.inventory.services import move_stock
from apps.sales.models import Sale, SaleItem, SaleStatus
from apps.sales.services import check_payment_method, refresh_payment_status
from apps.tenants.models import DocumentType, PaymentAccount
from apps.tenants.services import next_document_number

from .models import ItemCondition, RefundMethod, Return, ReturnItem, StoreCreditVoucher

VOUCHER_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


@dataclass
class ReturnLine:
    sale_item: SaleItem
    quantity: Decimal
    refund_amount: Decimal
    condition: str


@dataclass
class ReturnPlan:
    sale: Sale
    lines: list[ReturnLine] = field(default_factory=list)
    refund_total: Decimal = ZERO
    udhaar_reduced: Decimal = ZERO
    late: bool = False

    @property
    def available(self) -> Decimal:
        """Money still owed to the customer after udhaar is reduced."""
        return self.refund_total - self.udhaar_reduced


def _days_since(sale) -> int:
    return (timezone.localdate() - timezone.localdate(sale.created_at)).days


def plan_return(*, user, sale, items, lock=False) -> ReturnPlan:
    """Check the lines and work out the refund. `items`: [{sale_item, quantity, condition}]."""
    if sale.status != SaleStatus.COMPLETED:
        raise BusinessError("A voided bill cannot be returned.", "return_voided")
    if not items:
        raise BusinessError("Choose at least one item to return.", "empty_lines")
    plan = ReturnPlan(sale=sale)
    store = user.store
    if _days_since(sale) > store.return_days_limit:
        if not role_at_least(user.role, Role.MANAGER):
            raise BusinessError(
                f"This bill is older than {store.return_days_limit} days. A manager or the owner must do it.",
                "return_too_late",
            )
        plan.late = True

    qs = SaleItem.objects.filter(sale=sale).select_related("variant__product__unit")
    if lock:
        qs = qs.select_for_update(of=("self",))
    by_id = {i.pk: i for i in qs}
    seen = set()
    for line in items:
        item = by_id.get(line["sale_item"])
        if item is None:
            raise BusinessError("This item is not on the bill.", "item_not_on_bill")
        if item.pk in seen:
            raise BusinessError("Each bill line can appear only once.", "duplicate_line")
        seen.add(item.pk)
        if line.get("condition") not in ItemCondition.values:
            raise BusinessError("Choose back to stock or damaged.", "bad_condition")
        quantity = qty(line["quantity"], allow_decimal=item.variant.product.unit.allow_decimal)
        if quantity <= 0:
            raise BusinessError("Quantity must be more than zero.", "bad_quantity")
        left = item.quantity - item.returned_quantity
        if quantity > left:
            raise BusinessError(
                f"Only {left.normalize():f} {item.unit_short} of {item.sku} can be returned.",
                "too_much_returned",
            )
        if quantity == left:
            # Last units of the line get exactly what is left, so rounding never loses or adds paisa.
            already = item.return_items.aggregate(s=Sum("refund_amount"))["s"] or ZERO
            refund = money(item.line_total - already)
        else:
            refund = money(item.line_total * quantity / item.quantity)
        plan.lines.append(ReturnLine(item, quantity, refund, line["condition"]))
        plan.refund_total += refund

    if sale.balance_due > 0:
        plan.udhaar_reduced = min(plan.refund_total, sale.balance_due)
    return plan


def _new_voucher(store, customer, amount) -> StoreCreditVoucher:
    for _ in range(10):
        code = "V" + "".join(secrets.choice(VOUCHER_ALPHABET) for _ in range(7))
        if not StoreCreditVoucher.objects.for_store(store).filter(code=code).exists():
            return StoreCreditVoucher.objects.create(
                store=store, code=code, customer=customer, amount=amount, balance=amount
            )
    raise BusinessError("Could not make a voucher code. Try again.", "voucher_code")


def _payout(store, method, account_id, amount):
    """Validate how the rest of the refund is given back."""
    if amount <= 0:
        return "", None
    if method not in RefundMethod.values:
        raise BusinessError("Choose how to give the money back.", "refund_method_required")
    if method == RefundMethod.ACCOUNT:
        account = (
            PaymentAccount.objects.for_store(store).filter(pk=account_id).first() if account_id else None
        )
        if account is None:
            raise BusinessError("Choose the account the money is sent from.", "account_required")
        check_payment_method(store, account.account_type, account)
        return method, account
    return method, None


def _apply(*, user, branch, plan: ReturnPlan, reason, method, account, exchange_credit=ZERO) -> Return:
    store = user.store
    sale = Sale.objects.select_for_update().get(pk=plan.sale.pk)
    payout = plan.available - exchange_credit
    method, account = _payout(store, method, account, payout)
    ret = Return.objects.create(
        store=store,
        number=next_document_number(branch=branch, doc_type=DocumentType.RETURN),
        sale=sale,
        branch=branch,
        user=user,
        refund_total=plan.refund_total,
        udhaar_reduced=plan.udhaar_reduced,
        exchange_credit=exchange_credit,
        payout=payout,
        refund_method=method,
        refund_account=account,
        reason=(reason or "")[:255],
        late_approved=plan.late,
    )
    for line in plan.lines:
        item = line.sale_item
        ReturnItem.objects.create(
            ret=ret,
            sale_item=item,
            quantity=line.quantity,
            refund_amount=line.refund_amount,
            condition=line.condition,
        )
        SaleItem.objects.filter(pk=item.pk).update(returned_quantity=F("returned_quantity") + line.quantity)
        if line.condition == ItemCondition.RESTOCK:
            move_stock(
                variant=item.variant,
                branch=branch,
                quantity=line.quantity,
                movement_type=MovementType.RETURN,
                user=user,
                unit_cost=item.unit_cost,
                reference=ret.number,
                note=f"From {sale.number}",
            )

    sale.returned_total = money(sale.returned_total + plan.refund_total)
    fields = ["returned_total", "updated_at"]
    if plan.udhaar_reduced > 0:
        sale.balance_due = money(sale.balance_due - plan.udhaar_reduced)
        refresh_payment_status(sale)
        fields += ["balance_due", "payment_status"]
    sale.save(update_fields=fields)

    if sale.customer_id:
        add_spent(sale.customer, -plan.refund_total)
        if plan.udhaar_reduced > 0:
            post_ledger(
                customer=sale.customer,
                entry_type=LedgerEntryType.RETURN_CREDIT,
                amount=-plan.udhaar_reduced,
                user=user,
                sale=sale,
                note=ret.number,
            )
    if method == RefundMethod.VOUCHER:
        ret.voucher = _new_voucher(store, sale.customer, payout)
        ret.save(update_fields=["voucher", "updated_at"])
    return ret


def _sale_for(user, sale_id, lock=False) -> Sale:
    qs = Sale.objects.for_store(user.store_id)
    if lock:
        qs = qs.select_for_update()
    sale = qs.filter(pk=sale_id).first()
    if sale is None:
        raise BusinessError("Bill not found.", "not_found")
    return sale


def preview(*, user, sale_id, items) -> ReturnPlan:
    return plan_return(user=user, sale=_sale_for(user, sale_id), items=items)


@transaction.atomic
def create_return(
    *, user, branch, sale_id, items, refund_method="", refund_account=None, reason=""
) -> Return:
    sale = _sale_for(user, sale_id, lock=True)
    plan = plan_return(user=user, sale=sale, items=items, lock=True)
    return _apply(
        user=user, branch=branch, plan=plan, reason=reason, method=refund_method, account=refund_account
    )


@transaction.atomic
def exchange(*, user, branch, sale_id, items, new_sale, refund_method="", refund_account=None, reason=""):
    """Return items and sell new ones in one step. Returns (return, new_sale)."""
    from apps.sales.services import _create_sale, quote

    existing = Sale.objects.for_store(user.store_id).filter(uuid=new_sale["uuid"]).first()
    if existing:  # the till sent the same exchange twice
        return existing.exchange_returns.first(), existing

    sale = _sale_for(user, sale_id, lock=True)
    plan = plan_return(user=user, sale=sale, items=items, lock=True)
    priced = quote(
        user=user, branch=branch, items=new_sale["items"], bill_discount=new_sale.get("bill_discount") or "0"
    )
    credit = min(plan.available, priced.total)
    ret = _apply(
        user=user,
        branch=branch,
        plan=plan,
        reason=reason,
        method=refund_method,
        account=refund_account,
        exchange_credit=credit,
    )
    data = {
        **new_sale,
        "customer": new_sale.get("customer") or sale.customer_id,
        "_exchange": {"credit": credit, "reference": ret.number} if credit > 0 else None,
    }
    if not data.get("customer") and not data.get("customer_phone"):
        data["customer_name"] = data.get("customer_name") or sale.customer_name
    new = _create_sale(user=user, branch=branch, store=user.store, data=data)
    ret.exchange_sale = new
    ret.save(update_fields=["exchange_sale", "updated_at"])
    return ret, new
