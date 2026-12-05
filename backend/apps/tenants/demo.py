"""
Demo data for an existing store (`manage.py seed_demo --owner <username>`).

- Uses the owner's store and its current branch. Adds a "Railway Road" (RLY) branch only when the
  store has just one branch.
- Makes a demo manager and a demo cashier; never changes the owner or the store settings.
- Everything is made through the normal services, so stock, khata and bill rules are followed.
- Every row it makes is written to `DemoRecord`. `remove_demo()` deletes only those rows, and stops
  (deleting nothing) if the store's own data now depends on a demo row.
"""

import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.apps import apps
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import create_staff
from apps.catalog.models import Brand, Category, Product, Unit
from apps.catalog.services import create_product_with_variants
from apps.core.money import money
from apps.core.roles import Role
from apps.customers.models import Customer, CustomerLedgerEntry, CustomerPayment
from apps.customers.services import create_customer, receive_payment
from apps.inventory.models import StockMovement
from apps.inventory.services import stock_of, transfer_stock
from apps.returns.models import Return, StoreCreditVoucher
from apps.returns.services import create_return
from apps.sales.models import PaymentMethod, Sale
from apps.sales.services import create_sale, void_sale

from .models import Branch, DemoRecord, DocumentCounter, PaymentAccount
from .services import create_branch

DEMO_PASSWORD = "Demo@12345"
DEMO_ARTICLE_PREFIX = "DEMO-"
SECOND_BRANCH = ("Railway Road", "RLY")
DAYS_BACK = 14

# Models seed_demo can make rows in, and how each one reaches its store.
TRACKED = {
    "tenants.branch": "store",
    "accounts.user": "store",
    "accounts.userbranch": "user__store",
    "catalog.color": "store",
    "catalog.category": "store",
    "catalog.brand": "store",
    "catalog.product": "store",
    "catalog.productvariant": "store",
    "inventory.stockitem": "store",
    "inventory.stockmovement": "store",
    "customers.customer": "store",
    "customers.customerledgerentry": "store",
    "customers.customerpayment": "store",
    "customers.paymentallocation": "customer_payment__store",
    "sales.sale": "store",
    "sales.saleitem": "sale__store",
    "sales.payment": "sale__store",
    "sales.heldsale": "store",
    "returns.storecreditvoucher": "store",
    "returns.return": "store",
    "returns.returnitem": "ret__store",
}

# Children before parents, so nothing protected is deleted while still in use.
DELETE_ORDER = [
    "returns.returnitem",
    "returns.return",
    "customers.paymentallocation",
    "customers.customerledgerentry",
    "customers.customerpayment",
    "sales.payment",
    "sales.saleitem",
    "sales.sale",
    "returns.storecreditvoucher",
    "sales.heldsale",
    "inventory.stockmovement",
    "inventory.stockitem",
    "catalog.productvariant",
    "catalog.product",
    "catalog.category",
    "catalog.brand",
    "catalog.color",
    "customers.customer",
    "accounts.userbranch",
    "accounts.user",
    "tenants.branch",
]

# Rows that never stop a reset: login tokens (set to empty when a user goes), bill number counters
# (deleted together with a demo branch), and the demo list itself.
IGNORED_REFERENCES = {
    "token_blacklist.outstandingtoken",
    "token_blacklist.blacklistedtoken",
    "tenants.documentcounter",
    "tenants.demorecord",
}

CATEGORIES = ["Men Kurta", "Shalwar Kameez", "Jeans", "Unstitched Suits", "Fabric", "Kids", "Shawls"]
BRANDS = ["Zaib Collection", "Khanpur Textiles"]

# name, category, brand, unit, gender, fabric, sale, cost, sizes, colors, opening qty, low stock level
PRODUCTS = [
    ("Cotton Kurta", "Men Kurta", "Zaib Collection", "pc", "men", "Cotton", "2200", "1400",
     ["S", "M", "L", "XL"], ["White", "Sky Blue"], "6", "2"),
    ("Wash & Wear Shalwar Kameez", "Shalwar Kameez", "Khanpur Textiles", "pc", "men", "Wash & Wear",
     "3500", "2300", ["M", "L", "XL"], ["Black", "Grey"], "5", "2"),
    ("Denim Jeans", "Jeans", "", "pc", "men", "Denim", "2800", "1700",
     ["30", "32", "34", "36"], ["Blue"], "8", "2"),
    ("Printed Lawn 3-Piece", "Unstitched Suits", "Zaib Collection", "pc", "women", "Lawn",
     "4500", "3000", [""], ["Pink", "Mint", "Peach"], "7", "2"),
    ("Lawn Fabric", "Fabric", "Khanpur Textiles", "m", "women", "Lawn",
     "450", "280", [""], ["Red", "Yellow", "White"], "60", "10"),
    ("Latha Fabric", "Fabric", "Khanpur Textiles", "m", "men", "Latha",
     "380", "240", [""], ["White", "Off White"], "80", "10"),
    ("Kids Kurta Pajama", "Kids", "", "pc", "kids", "Cotton",
     "1600", "950", ["4-5Y", "6-7Y", "8-9Y"], ["Green", "Maroon"], "4", "1"),
    ("Ladies Shawl", "Shawls", "", "pc", "women", "Wool",
     "2800", "1800", [""], ["Brown", "Black", "Beige"], "5", "2"),
    ("Polo T-Shirt", "Men Kurta", "", "pc", "men", "Cotton",
     "1200", "700", ["S", "M", "L"], ["Navy", "White", "Red"], "10", "3"),
    ("Chiffon Dupatta", "Unstitched Suits", "", "pc", "women", "Chiffon",
     "900", "500", [""], ["Black", "Pink"], "3", "5"),
]  # fmt: skip

CUSTOMERS = [
    ("Ahmed Raza", "Model Town, Khanpur", None),
    ("Bilal Hussain", "Railway Road, Khanpur", "20000"),
    ("Ayesha Khan", "Shahi Bazar, Khanpur", None),
    ("Fatima Noor", "Ghalla Mandi, Khanpur", None),
    ("Usman Tariq", "Main Bazar, Khanpur", "15000"),
    ("Sana Iqbal", "Jinnah Colony, Khanpur", None),
]


class DemoError(Exception):
    """seed_demo cannot go on; the message says why (nothing was saved)."""


@dataclass
class SeedResult:
    store: object
    main_branch: Branch
    second_branch: Branch | None
    branch_created: bool
    manager: User
    cashier: User
    counts: dict = field(default_factory=dict)


@dataclass
class RemoveResult:
    deleted: dict = field(default_factory=dict)
    kept_branch: Branch | None = None
    kept_branch_reasons: list = field(default_factory=list)


# ------------------------------------------------------------------------------ lookups


def find_owner(username: str) -> User:
    owner = User.objects.select_related("store").filter(username__iexact=(username or "").strip()).first()
    if owner is None:
        raise DemoError(f'User "{username}" was not found.')
    if owner.role != Role.OWNER or owner.store_id is None:
        raise DemoError(f'User "{owner.username}" is not a store owner.')
    return owner


def has_demo(store) -> bool:
    return DemoRecord.objects.filter(store=store).exists()


def _tracked_ids(store) -> dict[str, list[int]]:
    ids: dict[str, list[int]] = {}
    for label, object_id in DemoRecord.objects.filter(store=store).values_list("model", "object_id"):
        ids.setdefault(label, []).append(object_id)
    return ids


# ------------------------------------------------------------------------------ remove


def _references_from_store_data(label: str, ids: list[int], tracked: dict) -> list[str]:
    """Rows that are not demo rows but point at these demo rows (they would block or be harmed)."""
    found = []
    model = apps.get_model(label)
    # include_hidden: many links use related_name="+" (e.g. Sale.branch, Sale.cashier).
    reverse = [
        f
        for f in model._meta.get_fields(include_hidden=True)
        if f.auto_created and not f.concrete and (f.one_to_many or f.one_to_one or f.many_to_many)
    ]
    for rel in reverse:
        related = rel.related_model
        related_label = related._meta.label_lower
        if related_label in IGNORED_REFERENCES:
            continue
        qs = related._base_manager.filter(**{f"{rel.field.name}__in": ids})
        if related_label in tracked:
            qs = qs.exclude(pk__in=tracked[related_label])
        count = qs.count()
        if count:
            found.append(f"{count} {related._meta.verbose_name_plural} ({rel.field.name})")
    return found


@transaction.atomic
def remove_demo(store) -> RemoveResult:
    """Delete only the rows seed_demo made for this store. Raises DemoError and deletes nothing if
    the store's own data now uses a demo row (a demo branch in use is kept instead)."""
    tracked = _tracked_ids(store)
    result = RemoveResult()
    if not tracked:
        return result

    problems = []
    for label, ids in tracked.items():
        refs = _references_from_store_data(label, ids, tracked)
        if not refs:
            continue
        if label == "tenants.branch":
            result.kept_branch = Branch.objects.filter(pk__in=ids).first()
            result.kept_branch_reasons = refs
            continue
        problems.append(f"- {apps.get_model(label)._meta.verbose_name_plural}: used by {', '.join(refs)}")
    if problems:
        raise DemoError(
            "Demo data was not removed, because data made after seeding uses it:\n"
            + "\n".join(problems)
            + "\nNothing was deleted."
        )

    for label in DELETE_ORDER:
        ids = tracked.get(label)
        if not ids:
            continue
        if label == "tenants.branch":
            if result.kept_branch is not None:
                continue
            DocumentCounter.objects.filter(branch_id__in=ids).delete()
        model = apps.get_model(label)
        deleted, _ = model._base_manager.filter(pk__in=ids).delete()
        result.deleted[label] = deleted

    records = DemoRecord.objects.filter(store=store)
    if result.kept_branch is not None:
        records = records.exclude(model="tenants.branch", object_id=result.kept_branch.pk)
    records.delete()
    return result


# ------------------------------------------------------------------------------ seed helpers


class _Seeder:
    def __init__(self, owner: User):
        self.owner = owner
        self.store = owner.store
        self.rng = random.Random(7)  # noqa: S311 - demo data, not security
        self.today = timezone.localdate()
        self.counts = {"sales": 0, "voided": 0, "returns": 0, "payments": 0}

    # ---------------------------------------------------------------- time helpers
    def at(self, days_ago: int, hour: int, minute: int = 0) -> datetime:
        day = self.today - timedelta(days=days_ago)
        return timezone.make_aware(datetime.combine(day, time(hour, minute)))

    def _stamp(self, qs, when):
        qs.update(created_at=when, updated_at=when)

    # ---------------------------------------------------------------- branches and staff
    def branches(self):
        active = Branch.objects.for_store(self.store).filter(is_active=True).order_by("id")
        main = self.owner.default_branch
        if main is None or main.store_id != self.store.id or not main.is_active:
            main = active.first()
        if main is None:
            raise DemoError("The store has no active branch.")
        created = False
        if Branch.objects.for_store(self.store).count() == 1:
            name, code = SECOND_BRANCH
            second = create_branch(
                store_id=self.store.id, name=name, code=code, address="Railway Road, Khanpur"
            )
            created = True
        else:
            second = active.exclude(pk=main.pk).first()
        return main, second, created

    def _free_username(self, base: str) -> str:
        name, n = base, 1
        while User.objects.filter(username__iexact=name).exists():
            n += 1
            name = f"{base}{n}"
        return name

    def staff(self, role, branch_ids, default_branch_id, first_name):
        user, _ = create_staff(
            actor=self.owner,
            username=self._free_username(f"{self.owner.username}_{role}"),
            role=role,
            branch_ids=branch_ids,
            default_branch_id=default_branch_id,
            first_name=first_name,
            last_name="(Demo)",
        )
        user.set_password(DEMO_PASSWORD)
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        return user

    # ---------------------------------------------------------------- catalog
    def _named(self, model, name):
        found = model.objects.for_store(self.store).filter(name__iexact=name).first()
        return found or model.objects.create(store=self.store, name=name)

    def _free_article(self, start: int) -> tuple[str, int]:
        n = start
        while (
            Product.objects.for_store(self.store)
            .filter(article_no__iexact=f"{DEMO_ARTICLE_PREFIX}{n:03d}")
            .exists()
        ):
            n += 1
        return f"{DEMO_ARTICLE_PREFIX}{n:03d}", n + 1

    def catalog(self, main):
        units = {u.short_name: u for u in Unit.objects.for_store(self.store)}
        if "pc" not in units or "m" not in units:
            raise DemoError('The store needs the "Piece" (pc) and "Meter" (m) units.')
        categories = {name: self._named(Category, name) for name in CATEGORIES}
        brands = {name: self._named(Brand, name) for name in BRANDS}
        variants = []
        next_no = 1
        for name, cat, brand, unit, gender, fabric, sale, cost, sizes, colors, qty, low in PRODUCTS:
            article, next_no = self._free_article(next_no)
            rows = [
                {"size": s, "color": c, "quantity": qty, "low_stock_level": low}
                for s in sizes
                for c in colors
            ]
            if name == "Kids Kurta Pajama":
                rows[-1]["quantity"] = "0"  # one size sold out, to show an empty item
            product = create_product_with_variants(
                user=self.owner,
                branch=main,
                data={
                    "name": name,
                    "article_no": article,
                    "category": categories[cat].id,
                    "brand": brands[brand].id if brand else None,
                    "unit": units[unit].id,
                    "gender": gender,
                    "fabric": fabric,
                    "season": "Summer" if fabric in ("Lawn", "Cotton") else "All season",
                    "sale_price": sale,
                    "cost_price": cost,
                    "variants": rows,
                },
            )
            variants += list(product.variants.select_related("product__unit"))
        start = self.at(DAYS_BACK + 1, 10)
        self._stamp(StockMovement.objects.filter(variant__in=variants), start)
        return variants

    def transfer(self, manager, main, second, variants):
        lines = []
        for v in variants:
            have = stock_of(v, main)
            if have <= 0:
                continue
            if v.product.unit.allow_decimal:
                lines.append({"variant": v.id, "quantity": "20"})
            elif have >= 4:
                lines.append({"variant": v.id, "quantity": "2"})
        number = transfer_stock(
            user=manager, from_branch=main, to_branch=second, lines=lines, note="Stock for new branch"
        )
        self._stamp(
            StockMovement.objects.for_store(self.store).filter(reference=number), self.at(DAYS_BACK, 11)
        )

    def customers(self):
        made = []
        n = 101
        for name, address, limit in CUSTOMERS:
            phone = f"03005550{n:03d}"
            while Customer.objects.for_store(self.store).filter(phone=phone).exists():
                n += 1
                phone = f"03005550{n:03d}"
            made.append(
                create_customer(
                    store=self.store,
                    name=name,
                    phone=phone,
                    address=address,
                    notes="Demo customer",
                    credit_limit=limit,
                )
            )
            n += 1
        return made

    # ---------------------------------------------------------------- bills
    def _pick_items(self, branch, variants):
        items = []
        for v in self.rng.sample(variants, k=len(variants)):
            have = stock_of(v, branch)
            if v.product.unit.allow_decimal:
                want = Decimal(self.rng.choice(["1.5", "2", "2.5", "3", "4.5", "5"]))
            else:
                want = Decimal(self.rng.choice(["1", "1", "1", "2"]))
            if have >= want:
                items.append({"variant": v.id, "quantity": str(want)})
            if len(items) >= self.rng.choice([1, 1, 2, 3]):
                break
        return items

    def sell(self, *, user, branch, items, kind, when, customer=None, bill_discount="0", accounts=None):
        """kind: cash / account / udhaar / partial. Returns the sale (already back-dated to `when`)."""
        from apps.sales.services import quote

        total = quote(user=user, branch=branch, items=items, bill_discount=bill_discount).total
        data = {"uuid": str(uuid.uuid4()), "items": items, "bill_discount": bill_discount}
        if customer is not None:
            data["customer"] = customer.id
        if kind == "cash":
            paid = money((total / 100).to_integral_value(rounding="ROUND_CEILING") * 100)
            data["payments"] = [{"method": PaymentMethod.CASH, "amount": str(paid)}]
            data["change_confirmed"] = True
        elif kind == "account":
            account = self.rng.choice(accounts)
            data["payments"] = [{"method": account.account_type, "account": account.id, "amount": str(total)}]
        else:
            paid = money((total / 2 / 100).to_integral_value() * 100) if kind == "partial" else money(0)
            data["payments"] = [{"method": PaymentMethod.CASH, "amount": str(paid)}] if paid > 0 else []
            data["due_date"] = self.today + timedelta(days=7)
        sale, _ = create_sale(user=user, branch=branch, data=data)
        self.counts["sales"] += 1
        if when is not None:
            self._stamp(Sale.objects.filter(pk=sale.pk), when)
            self._stamp(StockMovement.objects.for_store(self.store).filter(reference=sale.number), when)
            self._stamp(CustomerLedgerEntry.objects.filter(sale=sale), when)
            if sale.due_date:
                Sale.objects.filter(pk=sale.pk).update(due_date=timezone.localdate(when) + timedelta(days=7))
            sale.refresh_from_db()
        return sale

    def vasooli(self, *, user, branch, customer, when):
        customer.refresh_from_db()
        if customer.balance <= 0:
            return
        amount = max(
            money((customer.balance / 2 / 100).to_integral_value() * 100), money(min(customer.balance, 500))
        )
        payment = receive_payment(
            user=user,
            branch=branch,
            customer=customer,
            amount=min(amount, customer.balance),
            method=PaymentMethod.CASH,
            note="Demo payment",
        )
        self._stamp(CustomerPayment.objects.filter(pk=payment.pk), when)
        self._stamp(CustomerLedgerEntry.objects.filter(customer_payment=payment), when)
        self.counts["payments"] += 1

    def give_back(self, *, user, branch, sale, method, when, reason):
        item = sale.items.order_by("id").first()
        qty = "1" if not item.variant.product.unit.allow_decimal else str(min(item.quantity, Decimal("1")))
        ret = create_return(
            user=user,
            branch=branch,
            sale_id=sale.id,
            items=[{"sale_item": item.id, "quantity": qty, "condition": "restock"}],
            refund_method=method,
            reason=reason,
        )
        self._stamp(Return.objects.filter(pk=ret.pk), when)
        self._stamp(StockMovement.objects.for_store(self.store).filter(reference=ret.number), when)
        self._stamp(CustomerLedgerEntry.objects.filter(sale=sale, note=ret.number), when)
        if ret.voucher_id:
            self._stamp(StoreCreditVoucher.objects.filter(pk=ret.voucher_id), when)
        self.counts["returns"] += 1

    def bills(self, *, main, second, manager, cashier, variants, customers):
        accounts = list(
            PaymentAccount.objects.for_store(self.store).filter(
                is_active=True,
                account_type__in=[
                    PaymentMethod.JAZZCASH,
                    PaymentMethod.EASYPAISA,
                    PaymentMethod.BANK,
                    PaymentMethod.CARD,
                ],
            )
        )
        piece_bills = []
        customer_bills = []
        for days_ago in range(DAYS_BACK - 1, 0, -1):
            hour = 11
            for _ in range(self.rng.randint(2, 4)):
                hour += self.rng.randint(1, 2)
                when = self.at(days_ago, min(hour, 21), self.rng.randint(0, 59))
                use_second = second is not None and self.rng.random() < 0.35
                branch = second if use_second else main
                items = self._pick_items(branch, variants)
                if not items:
                    continue
                roll = self.rng.random()
                if roll < 0.2:
                    customer = self.rng.choice(customers)
                    kind = "udhaar" if roll < 0.1 else "partial"
                    sale = self.sell(
                        user=manager, branch=branch, items=items, kind=kind, when=when, customer=customer
                    )
                    customer_bills.append(sale)
                    continue
                user = manager if use_second else cashier
                kind = "account" if accounts and roll > 0.85 else "cash"
                customer = self.rng.choice(customers) if roll > 0.7 else None
                discount = "100" if user is manager and roll > 0.6 else "0"
                sale = self.sell(
                    user=user,
                    branch=branch,
                    items=items,
                    kind=kind,
                    when=when,
                    customer=customer,
                    bill_discount=discount,
                    accounts=accounts,
                )
                first = sale.items.order_by("id").first()
                if kind == "cash" and not first.variant.product.unit.allow_decimal:
                    piece_bills.append((days_ago, sale))

            if days_ago in (9, 5, 2):
                for customer in customers:
                    if any(b.customer_id == customer.id for b in customer_bills):
                        self.vasooli(
                            user=manager, branch=main, customer=customer, when=self.at(days_ago, 19, 30)
                        )
                        break

        # A return to cash and an exchange-free return as store credit voucher.
        old = [s for d, s in piece_bills if 4 <= d <= 8 and s.branch_id == main.id]
        if old:
            self.give_back(
                user=manager,
                branch=main,
                sale=old[0],
                method="cash",
                when=self.at(3, 17),
                reason="Size did not fit",
            )
        with_customer = [s for d, s in piece_bills if d <= 6 and s.customer_id and s.branch_id == main.id]
        if with_customer:
            self.give_back(
                user=manager,
                branch=main,
                sale=with_customer[-1],
                method="voucher",
                when=self.at(1, 18),
                reason="Color not liked",
            )

        # Today: a few live bills and one voided by mistake.
        for _ in range(3):
            items = self._pick_items(main, variants)
            if items:
                self.sell(user=cashier, branch=main, items=items, kind="cash", when=None)
        items = self._pick_items(main, variants)
        if items:
            wrong = self.sell(user=cashier, branch=main, items=items, kind="cash", when=None)
            void_sale(user=manager, sale=wrong, reason="Wrong item scanned")
            self.counts["voided"] += 1


# ------------------------------------------------------------------------------ seed


def _snapshot() -> dict[str, int]:
    return {label: apps.get_model(label)._base_manager.aggregate(m=Max("pk"))["m"] or 0 for label in TRACKED}


def _record_new_rows(store, before: dict[str, int]) -> dict[str, int]:
    records = []
    counts = {}
    for label, store_path in TRACKED.items():
        model = apps.get_model(label)
        ids = list(
            model._base_manager.filter(pk__gt=before[label], **{store_path: store}).values_list(
                "pk", flat=True
            )
        )
        counts[label] = len(ids)
        records += [DemoRecord(store=store, model=label, object_id=pk) for pk in ids]
    DemoRecord.objects.bulk_create(records)
    return counts


@transaction.atomic
def seed_demo(owner: User) -> SeedResult:
    """Fill the owner's store with demo data. All or nothing."""
    store = owner.store
    if has_demo(store):
        raise DemoError("This store already has demo data. Run again with --reset to remove it first.")
    before = _snapshot()
    s = _Seeder(owner)
    main, second, created = s.branches()
    branch_ids = [main.id] + ([second.id] if second else [])
    manager = s.staff(Role.MANAGER, branch_ids, main.id, "Demo Manager")
    cashier = s.staff(Role.CASHIER, branch_ids, main.id, "Demo Cashier")
    variants = s.catalog(main)
    if second is not None:
        s.transfer(manager, main, second, variants)
    customers = s.customers()
    s.bills(
        main=main, second=second, manager=manager, cashier=cashier, variants=variants, customers=customers
    )
    counts = _record_new_rows(store, before)
    counts.update(s.counts)
    return SeedResult(store, main, second, created, manager, cashier, counts)
