"""Customers, khata ledger and later payments (vasooli). docs/BUSINESS_RULES.md §8."""

import re
from decimal import Decimal

from django.db import transaction
from django.db.models import F

from apps.core.exceptions import BusinessError
from apps.core.money import ZERO, check_payment_amount, money

from .models import Customer, CustomerLedgerEntry, CustomerPayment, LedgerEntryType, PaymentAllocation


def normalize_phone(raw: str) -> str:
    """Pakistani mobile number → 03XXXXXXXXX (accepts +92 / 92 / spaces / dashes)."""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0092"):
        digits = digits[2:]
    if digits.startswith("92") and len(digits) == 12:
        digits = "0" + digits[2:]
    elif digits.startswith("3") and len(digits) == 10:
        digits = "0" + digits
    if not re.fullmatch(r"03\d{9}", digits):
        raise BusinessError(
            "Enter a mobile number like 0300 1234567.",
            "bad_phone",
            fields={"phone": ["Not a mobile number."]},
        )
    return digits


def _clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name or "").strip()
    if not name:
        raise BusinessError("Enter the customer's name.", "name_required", fields={"name": ["Required."]})
    return name[:120]


def create_customer(*, store, name, phone, address="", notes="", credit_limit=None) -> Customer:
    phone = normalize_phone(phone)
    if Customer.objects.for_store(store).filter(phone=phone).exists():
        raise BusinessError(
            "A customer with this mobile number already exists.",
            "phone_taken",
            fields={"phone": ["Already used."]},
        )
    return Customer.objects.create(
        store=store,
        name=_clean_name(name),
        phone=phone,
        address=address or "",
        notes=notes or "",
        credit_limit=money(credit_limit) if credit_limit not in (None, "") else None,
    )


def update_customer(customer, **data) -> Customer:
    if "phone" in data:
        phone = normalize_phone(data.pop("phone"))
        if Customer.objects.for_store(customer.store_id).filter(phone=phone).exclude(pk=customer.pk).exists():
            raise BusinessError(
                "A customer with this mobile number already exists.",
                "phone_taken",
                fields={"phone": ["Already used."]},
            )
        customer.phone = phone
    if "name" in data:
        customer.name = _clean_name(data.pop("name"))
    if "credit_limit" in data:
        limit = data.pop("credit_limit")
        customer.credit_limit = money(limit) if limit not in (None, "") else None
    for field in ("address", "notes", "is_active"):
        if field in data:
            setattr(customer, field, data.pop(field))
    customer.save()
    return customer


def find_or_create_customer(*, store, name, phone) -> Customer:
    """At the till: the mobile number finds the customer; a new number makes a new customer."""
    phone = normalize_phone(phone)
    customer = Customer.objects.for_store(store).filter(phone=phone).first()
    if customer:
        if not customer.is_active:
            raise BusinessError("This customer is turned off.", "inactive_customer")
        return customer
    return Customer.objects.create(store=store, name=_clean_name(name), phone=phone)


def post_ledger(*, customer, entry_type, amount, user=None, sale=None, customer_payment=None, note=""):
    """Add one khata row and update the customer's balance (row lock: two tills at once stay correct)."""
    amount = money(amount)
    locked = Customer.objects.select_for_update().get(pk=customer.pk)
    locked.balance = money(locked.balance + amount)
    locked.save(update_fields=["balance", "updated_at"])
    customer.balance = locked.balance
    return CustomerLedgerEntry.objects.create(
        store_id=customer.store_id,
        customer=customer,
        entry_type=entry_type,
        amount=amount,
        balance_after=locked.balance,
        sale=sale,
        customer_payment=customer_payment,
        note=note[:255],
        user=user,
    )


def add_spent(customer, amount):
    Customer.objects.filter(pk=customer.pk).update(total_spent=F("total_spent") + money(amount))


def apply_to_sale(sale, amount: Decimal):
    """Money applied to a bill: paid goes up, balance goes down, status follows."""
    from apps.sales.services import refresh_payment_status

    sale.paid_total = money(sale.paid_total + amount)
    sale.balance_due = money(sale.balance_due - amount)
    refresh_payment_status(sale)
    sale.save(update_fields=["paid_total", "balance_due", "payment_status", "updated_at"])


@transaction.atomic
def receive_payment(
    *, user, branch, customer, amount, method, account=None, reference="", sale=None, note="", slip=None
) -> CustomerPayment:
    """Vasooli: applied to the chosen bill, else to the oldest unpaid bills first."""
    from apps.sales.models import Sale, SaleStatus
    from apps.sales.services import check_payment_method
    from apps.tenants.models import DocumentType
    from apps.tenants.services import next_document_number

    amount = money(amount)
    if amount <= 0:
        raise BusinessError(
            "Amount must be more than zero.", "bad_amount", fields={"amount": ["More than 0."]}
        )
    check_payment_amount(amount)
    account = check_payment_method(customer.store, method, account)
    customer = Customer.objects.select_for_update().get(pk=customer.pk)

    open_bills = Sale.objects.for_store(customer.store_id).filter(
        customer=customer, status=SaleStatus.COMPLETED, balance_due__gt=0
    )
    if sale is not None:
        bill = open_bills.select_for_update().filter(pk=sale.pk).first()
        if bill is None:
            raise BusinessError("This bill has nothing left to pay.", "bill_paid")
        if amount > bill.balance_due:
            raise BusinessError(
                f"Bill {bill.number} has only Rs {bill.balance_due} left.",
                "more_than_due",
                fields={"amount": ["Too much."]},
            )
        targets = [bill]
    else:
        targets = list(open_bills.select_for_update().order_by("created_at", "id"))
        due = sum((b.balance_due for b in targets), ZERO)
        if due <= 0:
            raise BusinessError("This customer has no udhaar to pay.", "nothing_due")
        if amount > due:
            raise BusinessError(
                f"Customer owes only Rs {due}.", "more_than_due", fields={"amount": ["More than the udhaar."]}
            )

    payment = CustomerPayment.objects.create(
        store_id=customer.store_id,
        number=next_document_number(branch=branch, doc_type=DocumentType.PAYMENT),
        customer=customer,
        branch=branch,
        amount=amount,
        method=method,
        account=account,
        reference=reference or "",
        note=note or "",
        user=user,
        **({"slip": slip} if slip else {}),
    )
    left = amount
    for bill in targets:
        if left <= 0:
            break
        part = min(left, bill.balance_due)
        PaymentAllocation.objects.create(customer_payment=payment, sale=bill, amount=part)
        apply_to_sale(bill, part)
        left -= part
    post_ledger(
        customer=customer,
        entry_type=LedgerEntryType.PAYMENT,
        amount=-amount,
        user=user,
        customer_payment=payment,
    )
    return payment
