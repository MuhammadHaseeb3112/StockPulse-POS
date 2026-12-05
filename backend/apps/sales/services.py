"""Billing: create a bill, payments, udhaar, void, held bills. docs/BUSINESS_RULES.md §8, §10."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.core.exceptions import BusinessError
from apps.core.money import ZERO, check_payment_amount, money
from apps.core.permissions import can_give_credit
from apps.core.roles import Role, role_at_least
from apps.customers.models import Customer, LedgerEntryType
from apps.customers.services import add_spent, find_or_create_customer, post_ledger
from apps.inventory.models import MovementType
from apps.inventory.services import move_stock
from apps.tenants.models import DocumentType, PaymentAccount
from apps.tenants.services import next_document_number

from .models import ACCOUNT_METHODS, Payment, PaymentMethod, PaymentStatus, Sale, SaleItem, SaleStatus
from .pricing import price_bill

# Small bills may always take this much more than their total (e.g. a 5,000 note for Rs 300).
MIN_OVERPAY_ROOM = money("100000")


def refresh_payment_status(sale):
    if sale.balance_due <= 0:
        sale.payment_status = PaymentStatus.PAID
    elif sale.paid_total > 0:
        sale.payment_status = PaymentStatus.PARTIAL
    else:
        sale.payment_status = PaymentStatus.UNPAID


def check_payment_method(store, method, account):
    """Cash needs no account. Bank / JazzCash / EasyPaisa / card need a store account of that type."""
    if method != PaymentMethod.CASH and method not in ACCOUNT_METHODS:
        raise BusinessError("Choose how the money was paid.", "bad_method")
    if account is not None and not isinstance(account, PaymentAccount):
        account = PaymentAccount.objects.for_store(store).filter(pk=account).first()
        if account is None:
            raise BusinessError("Payment account not found.", "bad_account")
    if account is not None:
        if account.store_id != store.id or not account.is_active:
            raise BusinessError("Payment account not found.", "bad_account")
        if account.account_type != method:
            raise BusinessError(f"{account.name} is not a {method} account.", "bad_account")
    elif method != PaymentMethod.CASH:
        raise BusinessError("Choose which account received the money.", "account_required")
    return account


def take_voucher(store, code, amount):
    """Use store credit at the till: the voucher must exist, be active, not expired and have enough left."""
    from apps.returns.models import StoreCreditVoucher

    code = (code or "").strip().upper()
    voucher = StoreCreditVoucher.objects.for_store(store).select_for_update().filter(code=code).first()
    if voucher is None or not voucher.is_active:
        raise BusinessError(
            "Voucher not found.", "voucher_not_found", fields={"voucher_code": ["Not found."]}
        )
    if voucher.expires_at and voucher.expires_at < timezone.localdate():
        raise BusinessError(f"Voucher {voucher.code} has expired.", "voucher_expired")
    if amount > voucher.balance:
        raise BusinessError(
            f"Voucher {voucher.code} has only Rs {voucher.balance:,.2f} left.", "voucher_balance"
        )
    voucher.balance = money(voucher.balance - amount)
    voucher.save(update_fields=["balance", "updated_at"])
    return voucher


def give_back_voucher(voucher, amount):
    from apps.returns.models import StoreCreditVoucher

    locked = StoreCreditVoucher.objects.select_for_update().get(pk=voucher.pk)
    locked.balance = money(locked.balance + amount)
    locked.save(update_fields=["balance", "updated_at"])


def load_items(store, items):
    """[{variant: id, quantity, manual_discount}] → same with ProductVariant objects."""
    ids = [item["variant"] for item in items]
    variants = ProductVariant.objects.for_store(store).select_related("product__unit").in_bulk(ids)
    missing = [vid for vid in ids if vid not in variants]
    if missing:
        raise BusinessError("Some items were not found.", "variant_not_found", fields={"variant": missing})
    return [{**item, "variant": variants[item["variant"]]} for item in items]


def check_discount_limit(user, store, priced):
    if role_at_least(user.role, Role.MANAGER):
        return
    limit = money(store.cashier_max_discount_percent)
    if priced.manual_discount > 0 and priced.manual_percent > limit:
        raise BusinessError(
            f"Discount is more than {limit:.0f}%. A manager or the owner must give it.", "discount_limit"
        )


def quote(*, user, branch, items, bill_discount="0"):
    """Price a cart without saving (the till shows server totals)."""
    store = user.store
    priced = price_bill(
        store=store, branch=branch, items=load_items(store, items), bill_discount=bill_discount
    )
    check_discount_limit(user, store, priced)
    return priced


def _resolve_customer(store, data):
    customer = data.get("customer")
    if customer is not None:
        found = Customer.objects.for_store(store).filter(pk=customer).first()
        if found is None:
            raise BusinessError("Customer not found.", "customer_not_found")
        if not found.is_active:
            raise BusinessError("This customer is turned off.", "inactive_customer")
        return found
    if data.get("customer_phone"):
        return find_or_create_customer(
            store=store, name=data.get("customer_name", ""), phone=data["customer_phone"]
        )
    return None


def create_sale(*, user, branch, data) -> tuple[Sale, bool]:
    """Make a bill. Returns (sale, created). The same uuid twice returns the first bill."""
    store = user.store
    existing = Sale.objects.for_store(store).filter(uuid=data["uuid"]).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            return _create_sale(user=user, branch=branch, store=store, data=data), True
    except IntegrityError:
        existing = Sale.objects.for_store(store).filter(uuid=data["uuid"]).first()
        if existing:
            return existing, False
        raise


def _create_sale(*, user, branch, store, data) -> Sale:
    priced = quote(
        user=user, branch=branch, items=data["items"], bill_discount=data.get("bill_discount") or "0"
    )

    payments = []  # (method, account, amount, reference, voucher)
    for p in data.get("payments") or []:
        amount = money(p["amount"])
        if amount <= 0:
            raise BusinessError("Payment amount must be more than zero.", "bad_amount")
        check_payment_amount(amount)
        if p["method"] == PaymentMethod.VOUCHER:
            voucher = take_voucher(store, p.get("voucher_code") or p.get("reference") or "", amount)
            payments.append((PaymentMethod.VOUCHER, None, amount, voucher.code, voucher))
            continue
        account = check_payment_method(store, p["method"], p.get("account"))
        payments.append((p["method"], account, amount, p.get("reference") or "", None))
    exchange = data.get("_exchange")  # set only by returns.services.exchange, never by the client
    if exchange:
        payments.insert(0, (PaymentMethod.EXCHANGE, None, exchange["credit"], exchange["reference"], None))
    received = sum((p[2] for p in payments), ZERO)
    total = priced.total
    change = max(received - total, ZERO)
    credit = (PaymentMethod.VOUCHER, PaymentMethod.EXCHANGE)
    cash_like = sum((p[2] for p in payments if p[0] not in credit), ZERO)
    if change > cash_like:
        raise BusinessError("Voucher or exchange credit cannot be given back as cash.", "voucher_no_change")
    # A bill may take at most 10 times its total (always at least total + Rs 100,000 for small bills).
    most = max(total * 10, total + MIN_OVERPAY_ROOM)
    if received > most:
        raise BusinessError(
            f"Received Rs {received:,.2f} is far more than the bill (Rs {total:,.2f}). Check the amount.",
            "amount_too_large",
            fields={"payments": ["Amount too large."]},
        )
    if change > 0 and not data.get("change_confirmed"):
        raise BusinessError(
            f"Return Rs {change:,.2f} cash to the customer?",
            "change_not_confirmed",
            fields={"change": [f"{change:.2f}"]},
        )
    paid = min(received, total)
    balance = total - paid

    customer = _resolve_customer(store, data)
    due_date = data.get("due_date")
    if balance > 0:
        if customer is None:
            raise BusinessError("Udhaar needs a customer name and mobile number.", "customer_required")
        if not can_give_credit(user):
            raise BusinessError("You cannot give udhaar. Ask a manager.", "credit_not_allowed")
        if due_date is None:
            raise BusinessError("Choose when the udhaar will be paid.", "due_date_required")
        if due_date < timezone.localdate():
            raise BusinessError("Due date cannot be in the past.", "bad_due_date")
        locked = Customer.objects.select_for_update().get(pk=customer.pk)
        if (
            locked.credit_limit is not None
            and locked.balance + balance > locked.credit_limit
            and not role_at_least(user.role, Role.MANAGER)
        ):
            raise BusinessError(
                f"{locked.name} would owe more than the limit of Rs {locked.credit_limit:,.2f}. "
                "Ask a manager.",
                "credit_limit",
            )
    else:
        due_date = None

    sale = Sale(
        store=store,
        uuid=data["uuid"],
        number=next_document_number(branch=branch, doc_type=DocumentType.SALE),
        branch=branch,
        cashier=user,
        customer=customer,
        customer_name=customer.name if customer else (data.get("customer_name") or "")[:120],
        customer_phone=customer.phone if customer else "",
        subtotal=priced.subtotal,
        promotion_discount=priced.promotion_discount,
        manual_discount=priced.manual_discount,
        discount_total=priced.discount_total,
        tax_total=priced.tax_total,
        total=total,
        received_total=received,
        change_given=change,
        paid_total=paid,
        balance_due=balance,
        due_date=due_date,
        note=(data.get("note") or "")[:255],
    )
    refresh_payment_status(sale)
    sale.save()

    for line in priced.lines:
        v = line.variant
        SaleItem.objects.create(
            sale=sale,
            variant=v,
            product_name=v.product.name,
            article_no=v.product.article_no,
            size=v.size,
            color=v.color,
            sku=v.sku,
            barcode=v.barcode,
            unit_short=v.product.unit.short_name,
            quantity=line.quantity,
            list_price=line.list_price,
            promotion=line.promotion,
            promotion_name=line.promotion_name,
            promotion_discount=line.promotion_discount,
            manual_discount=line.manual_discount,
            tax_amount=line.tax_amount,
            line_total=line.line_total,
            unit_cost=v.effective_cost,
        )
        move_stock(
            variant=v,
            branch=branch,
            quantity=-line.quantity,
            movement_type=MovementType.SALE,
            user=user,
            unit_cost=v.effective_cost,
            reference=sale.number,
        )

    Payment.objects.bulk_create(
        [
            Payment(sale=sale, method=m, account=a, amount=amt, reference=ref, voucher=v)
            for m, a, amt, ref, v in payments
        ]
    )
    if customer:
        add_spent(customer, total)
        if balance > 0:
            post_ledger(
                customer=customer,
                entry_type=LedgerEntryType.SALE_CREDIT,
                amount=balance,
                user=user,
                sale=sale,
            )
    return sale


@transaction.atomic
def void_sale(*, user, sale, reason) -> Sale:
    """Bill made by mistake: same day, whole bill, manager/owner, reason. Stock comes back."""
    reason = (reason or "").strip()
    if not reason:
        raise BusinessError(
            "Write why the bill is voided.", "reason_required", fields={"reason": ["Required."]}
        )
    sale = Sale.objects.select_for_update().get(pk=sale.pk)
    if sale.status == SaleStatus.VOIDED:
        raise BusinessError("This bill is already voided.", "already_voided")
    if timezone.localdate(sale.created_at) != timezone.localdate():
        raise BusinessError("Only today's bills can be voided. Use a return instead.", "void_too_late")
    if sale.items.filter(returned_quantity__gt=0).exists():
        raise BusinessError("This bill has returns. Use a return instead.", "void_has_returns")
    if sale.allocations.exists():
        raise BusinessError(
            "Udhaar payments were received on this bill. Use a return instead.", "void_has_payments"
        )
    if sale.payments.filter(method=PaymentMethod.EXCHANGE).exists():
        raise BusinessError("This bill is part of an exchange. Use a return instead.", "void_has_exchange")
    for payment in sale.payments.filter(method=PaymentMethod.VOUCHER).select_related("voucher"):
        give_back_voucher(payment.voucher, payment.amount)

    for item in sale.items.select_related("variant__product__unit"):
        move_stock(
            variant=item.variant,
            branch=sale.branch,
            quantity=item.quantity,
            movement_type=MovementType.VOID,
            user=user,
            unit_cost=item.unit_cost,
            reference=sale.number,
            note=reason,
        )
    if sale.customer_id:
        add_spent(sale.customer, -sale.total)
        if sale.balance_due > 0:
            post_ledger(
                customer=sale.customer,
                entry_type=LedgerEntryType.SALE_VOID,
                amount=-sale.balance_due,
                user=user,
                sale=sale,
                note=reason,
            )
    sale.status = SaleStatus.VOIDED
    sale.voided_by = user
    sale.voided_at = timezone.now()
    sale.void_reason = reason[:255]
    sale.balance_due = ZERO
    sale.save(update_fields=["status", "voided_by", "voided_at", "void_reason", "balance_due", "updated_at"])
    return sale
