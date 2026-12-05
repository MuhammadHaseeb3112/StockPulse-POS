"""seed_demo fills an existing store; --reset removes only the rows seed_demo made."""

import uuid
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Sum
from django.test import TestCase

from apps.accounts.models import User, UserBranch
from apps.catalog.models import Product, Unit
from apps.catalog.services import create_product_with_variants
from apps.core.roles import Role
from apps.core.tests.factories import make_branch, make_store, make_user
from apps.customers.models import Customer, CustomerLedgerEntry
from apps.customers.services import create_customer
from apps.inventory.models import StockItem, StockMovement
from apps.sales.models import Sale
from apps.sales.services import create_sale
from apps.tenants.demo import DEMO_PASSWORD, DemoError, find_owner, remove_demo, seed_demo
from apps.tenants.models import Branch, DemoRecord, Store


class SeedDemoTests(TestCase):
    def setUp(self):
        self.store = make_store("Test Store", cashier_max_discount_percent="7.00", return_days_limit=10)
        self.main = make_branch(self.store, "MAIN", name="Main")
        self.owner = make_user(
            self.store, Role.OWNER, default_branch=self.main, username="testuser", password="Owner-pass-1"
        )
        piece = Unit.objects.get(store=self.store, short_name="pc")
        product = create_product_with_variants(
            user=self.owner,
            branch=self.main,
            data={
                "name": "My Shirt",
                "article_no": "MY-1",
                "unit": piece.id,
                "sale_price": "1000",
                "variants": [{"size": "M", "color": "White", "quantity": "5"}],
            },
        )
        self.my_variant = product.variants.get()
        self.my_customer = create_customer(store=self.store, name="Real Customer", phone="03001112223")
        self.my_sale = self.sell(self.owner, self.my_variant, customer=self.my_customer)
        self.other = make_store("Other")
        self.other_branch = make_branch(self.other, "MAIN")
        self.other_owner = make_user(self.other, Role.OWNER, default_branch=self.other_branch)

    def sell(self, user, variant, customer=None, branch=None):
        data = {
            "uuid": str(uuid.uuid4()),
            "items": [{"variant": variant.id, "quantity": "1"}],
            "payments": [{"method": "cash", "amount": str(variant.effective_price)}],
        }
        if customer:
            data["customer"] = customer.id
        sale, _ = create_sale(user=user, branch=branch or self.main, data=data)
        return sale

    def own_rows(self):
        return {
            "users": set(User.objects.values_list("pk", flat=True)),
            "products": set(Product.objects.values_list("pk", flat=True)),
            "sales": set(Sale.objects.values_list("pk", flat=True)),
            "customers": set(Customer.objects.values_list("pk", flat=True)),
            "movements": set(StockMovement.objects.values_list("pk", flat=True)),
            "branches": set(Branch.objects.values_list("pk", flat=True)),
        }

    # ------------------------------------------------------------------ seeding

    def test_seed_uses_existing_store_and_adds_railway_road(self):
        stores = Store.objects.count()
        result = seed_demo(find_owner("testuser"))
        self.assertEqual(Store.objects.count(), stores)
        self.assertEqual(result.main_branch, self.main)
        self.assertTrue(result.branch_created)
        self.assertEqual((result.second_branch.name, result.second_branch.code), ("Railway Road", "RLY"))
        self.assertTrue(Product.objects.for_store(self.store).filter(article_no__startswith="DEMO-").exists())
        self.assertTrue(Sale.objects.for_store(self.store).filter(branch=result.second_branch).exists())

    def test_no_new_branch_when_store_already_has_two(self):
        bazar = make_branch(self.store, "BZR", name="Bazar")
        result = seed_demo(self.owner)
        self.assertFalse(result.branch_created)
        self.assertEqual(result.second_branch, bazar)
        self.assertFalse(Branch.objects.filter(code="RLY").exists())

    def test_demo_users_and_owner_unchanged(self):
        before = User.objects.get(pk=self.owner.pk)
        store_before = Store.objects.filter(pk=self.store.pk).values().get()
        result = seed_demo(self.owner)
        after = User.objects.get(pk=self.owner.pk)
        self.assertEqual(after.password, before.password)
        self.assertEqual(after.default_branch_id, before.default_branch_id)
        self.assertTrue(after.check_password("Owner-pass-1"))
        store_after = Store.objects.filter(pk=self.store.pk).values().get()
        store_before.pop("updated_at"), store_after.pop("updated_at")
        self.assertEqual(store_after, store_before)

        for user, role in ((result.manager, Role.MANAGER), (result.cashier, Role.CASHIER)):
            user.refresh_from_db()
            self.assertEqual(user.role, role)
            self.assertEqual(user.store_id, self.store.id)
            self.assertTrue(user.check_password(DEMO_PASSWORD))
            self.assertFalse(user.must_change_password)
            self.assertEqual(
                set(user.branch_links.values_list("branch_id", flat=True)),
                {self.main.id, result.second_branch.id},
            )
        self.assertEqual(result.manager.username, "testuser_manager")
        self.assertEqual(result.cashier.username, "testuser_cashier")

    def test_existing_data_not_changed(self):
        stock = StockItem.objects.get(variant=self.my_variant).quantity
        movements = StockMovement.objects.filter(variant=self.my_variant).count()
        sale = Sale.objects.filter(pk=self.my_sale.pk).values().get()
        customer = Customer.objects.filter(pk=self.my_customer.pk).values().get()
        seed_demo(self.owner)
        self.assertEqual(StockItem.objects.get(variant=self.my_variant).quantity, stock)
        self.assertEqual(Sale.objects.filter(pk=self.my_sale.pk).values().get(), sale)
        self.assertEqual(Customer.objects.filter(pk=self.my_customer.pk).values().get(), customer)
        self.assertEqual(StockMovement.objects.filter(variant=self.my_variant).count(), movements)

    def test_stock_and_khata_add_up(self):
        seed_demo(self.owner)
        for item in StockItem.objects.for_store(self.store):
            total = StockMovement.objects.filter(variant=item.variant, branch=item.branch).aggregate(
                t=Sum("quantity")
            )["t"]
            self.assertEqual(total, item.quantity)
            self.assertGreaterEqual(item.quantity, 0)
            running = 0
            for m in StockMovement.objects.filter(variant=item.variant, branch=item.branch).order_by(
                "created_at", "id"
            ):
                running += m.quantity
                self.assertEqual(running, m.balance_after)
        for customer in Customer.objects.for_store(self.store):
            ledger = (
                CustomerLedgerEntry.objects.filter(customer=customer).aggregate(t=Sum("amount"))["t"] or 0
            )
            due = (
                Sale.objects.filter(customer=customer, status="completed").aggregate(t=Sum("balance_due"))[
                    "t"
                ]
                or 0
            )
            self.assertEqual(ledger, customer.balance)
            self.assertEqual(due, customer.balance)

    def test_other_store_untouched(self):
        seed_demo(self.owner)
        for model in (Product, Sale, Customer, StockMovement):
            self.assertFalse(model.objects.for_store(self.other).exists())
        self.assertFalse(DemoRecord.objects.filter(store=self.other).exists())

    def test_seed_twice_needs_reset(self):
        seed_demo(self.owner)
        with self.assertRaises(DemoError):
            seed_demo(self.owner)

    def test_owner_must_be_an_owner(self):
        cashier = make_user(self.store, Role.CASHIER, username="cash1")
        with self.assertRaises(DemoError):
            find_owner(cashier.username)
        with self.assertRaises(DemoError):
            find_owner("nobody")

    # ------------------------------------------------------------------ reset

    def test_remove_deletes_only_demo_rows(self):
        before = self.own_rows()
        seed_demo(self.owner)
        result = remove_demo(self.store)
        self.assertIsNone(result.kept_branch)
        self.assertEqual(self.own_rows(), before)
        self.assertFalse(DemoRecord.objects.exists())
        self.assertEqual(StockItem.objects.get(variant=self.my_variant).quantity, 4)
        # Seeding again after a reset works and reuses the usernames.
        result = seed_demo(self.owner)
        self.assertEqual(result.cashier.username, "testuser_cashier")

    def test_remove_stops_when_own_bill_uses_demo_product(self):
        seed_demo(self.owner)
        demo_variant = Product.objects.get(store=self.store, article_no="DEMO-001").variants.first()
        self.sell(self.owner, demo_variant)
        records = DemoRecord.objects.count()
        sales = Sale.objects.count()
        with self.assertRaisesMessage(DemoError, "Nothing was deleted"):
            remove_demo(self.store)
        self.assertEqual(DemoRecord.objects.count(), records)
        self.assertEqual(Sale.objects.count(), sales)

    def test_remove_stops_when_demo_cashier_made_a_real_bill(self):
        result = seed_demo(self.owner)
        self.sell(result.cashier, self.my_variant)
        with self.assertRaises(DemoError):
            remove_demo(self.store)
        self.assertTrue(User.objects.filter(pk=result.cashier.pk).exists())

    def test_demo_branch_in_use_is_kept(self):
        result = seed_demo(self.owner)
        staff = make_user(
            self.store, Role.CASHIER, username="real.cashier", default_branch=result.second_branch
        )
        UserBranch.objects.create(user=staff, branch=result.second_branch)
        removed = remove_demo(self.store)
        self.assertEqual(removed.kept_branch, result.second_branch)
        self.assertTrue(Branch.objects.filter(pk=result.second_branch.pk).exists())
        self.assertTrue(UserBranch.objects.filter(user=staff).exists())
        self.assertFalse(Product.objects.filter(article_no__startswith="DEMO-").exists())
        # The kept branch is still listed, so a later reset can remove it once it is free.
        self.assertEqual(list(DemoRecord.objects.values_list("model", flat=True)), ["tenants.branch"])

    def test_login_token_does_not_block_reset(self):
        from rest_framework_simplejwt.tokens import RefreshToken

        result = seed_demo(self.owner)
        RefreshToken.for_user(result.cashier)
        remove_demo(self.store)
        self.assertFalse(User.objects.filter(pk=result.cashier.pk).exists())

    # ------------------------------------------------------------------ command

    def test_command_prints_usernames(self):
        out = StringIO()
        call_command("seed_demo", "--owner", "testuser", stdout=out)
        text = out.getvalue()
        self.assertIn("Manager: testuser_manager", text)
        self.assertIn("Cashier: testuser_cashier", text)
        self.assertIn(DEMO_PASSWORD, text)
        self.assertIn("Railway Road (RLY)", text)

        out = StringIO()
        call_command("seed_demo", "--owner", "testuser", "--reset", "--remove-only", stdout=out)
        self.assertIn("Removed old demo data", out.getvalue())
        self.assertFalse(DemoRecord.objects.exists())

    def test_command_errors(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", "--owner", "nobody", stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command("seed_demo", "--owner", "testuser", "--remove-only", stdout=StringIO())
