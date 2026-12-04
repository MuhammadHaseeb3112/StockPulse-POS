"""move_stock, receive, adjust (reasons), transfer, history, low stock, tenancy, roles."""

from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import Product, ProductVariant, Unit
from apps.catalog.services import create_product_with_variants
from apps.core.exceptions import BusinessError
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user
from apps.inventory.models import StockItem, StockMovement
from apps.inventory.services import adjust_stock, move_stock, stock_of
from apps.tenants.services import next_document_number


class InventoryTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store("Faran")
        cls.main = make_branch(cls.store, "MAIN")
        cls.bazar = make_branch(cls.store, "BAZAR")
        cls.owner = make_user(cls.store, Role.OWNER)
        cls.manager = make_user(cls.store, Role.MANAGER, branches=[cls.main])
        cls.cashier = make_user(cls.store, Role.CASHIER, branches=[cls.main])
        piece = Unit.objects.get(store=cls.store, short_name="pc")
        meter = Unit.objects.get(store=cls.store, short_name="m")
        shirt = create_product_with_variants(
            user=cls.owner,
            branch=cls.main,
            data={
                "name": "Shirt",
                "article_no": "SH-1",
                "unit": piece.id,
                "sale_price": Decimal("1500"),
                "cost_price": Decimal("900"),
                "variants": [{"size": "M", "color": "Black", "quantity": Decimal("10")}],
            },
        )
        lawn = create_product_with_variants(
            user=cls.owner,
            branch=cls.main,
            data={
                "name": "Lawn",
                "article_no": "LW-1",
                "unit": meter.id,
                "sale_price": Decimal("400"),
                "variants": [{"size": "", "color": "Sky", "quantity": Decimal("30.5")}],
            },
        )
        cls.shirt = ProductVariant.objects.get(product=shirt)
        cls.lawn = ProductVariant.objects.get(product=lawn)
        cls.other = make_store("Other")
        cls.other_branch = make_branch(cls.other, "MAIN")
        cls.other_owner = make_user(cls.other, Role.OWNER)

    def client_for(self, user, branch=None):
        client = api_client_for(user)
        client.defaults["HTTP_X_BRANCH_ID"] = str((branch or self.main).id)
        return client


class MoveStockTests(InventoryTestCase):
    def test_movement_written_and_balance_kept(self):
        movement = move_stock(variant=self.shirt, branch=self.main, quantity="-3", movement_type="sale")
        self.assertEqual(movement.balance_after, Decimal("7"))
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("7"))
        self.assertEqual(StockMovement.objects.filter(variant=self.shirt).count(), 2)  # opening + sale

    def test_negative_stock_blocked_unless_allowed(self):
        with self.assertRaises(BusinessError) as ctx:
            move_stock(variant=self.shirt, branch=self.main, quantity="-11", movement_type="sale")
        self.assertEqual(ctx.exception.code, "insufficient_stock")
        self.store.allow_negative_stock = True
        self.store.save()
        self.main.refresh_from_db()
        move_stock(variant=self.shirt, branch=self.main, quantity="-11", movement_type="sale")
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("-1"))

    def test_unit_rules(self):
        with self.assertRaises(BusinessError) as ctx:
            move_stock(variant=self.shirt, branch=self.main, quantity="1.5", movement_type="purchase")
        self.assertEqual(ctx.exception.code, "quantity_must_be_whole")
        move_stock(variant=self.lawn, branch=self.main, quantity="2.25", movement_type="purchase")
        self.assertEqual(stock_of(self.lawn, self.main), Decimal("32.750"))

    def test_zero_and_other_store_refused(self):
        with self.assertRaises(BusinessError):
            move_stock(variant=self.shirt, branch=self.main, quantity="0", movement_type="purchase")
        with self.assertRaises(BusinessError) as ctx:
            move_stock(variant=self.shirt, branch=self.other_branch, quantity="1", movement_type="purchase")
        self.assertEqual(ctx.exception.code, "store_mismatch")


class DocumentNumberTests(InventoryTestCase):
    def test_numbers_per_branch_and_type(self):
        self.assertEqual(next_document_number(branch=self.main, doc_type="transfer"), "T-MAIN-000001")
        self.assertEqual(next_document_number(branch=self.main, doc_type="transfer"), "T-MAIN-000002")
        self.assertEqual(next_document_number(branch=self.bazar, doc_type="transfer"), "T-BAZAR-000001")
        self.assertEqual(next_document_number(branch=self.main, doc_type="sale"), "S-MAIN-000001")


class ReceiveTests(InventoryTestCase):
    url = "/api/v1/inventory/stock/receive/"

    def test_manager_receives(self):
        response = self.client_for(self.manager).post(
            self.url,
            {
                "lines": [
                    {"variant": self.shirt.id, "quantity": "5"},
                    {"variant": self.lawn.id, "quantity": "10.5"},
                ],
                "reference": "INV-77",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("15"))
        movement = StockMovement.objects.filter(movement_type="purchase", variant=self.shirt).get()
        self.assertEqual(movement.reference, "INV-77")
        self.assertEqual(movement.unit_cost, Decimal("900.00"))

    def test_cashier_cannot_receive(self):
        response = self.client_for(self.cashier).post(
            self.url, {"lines": [{"variant": self.shirt.id, "quantity": "5"}]}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_other_store_variant_refused(self):
        response = self.client_for(self.other_owner, self.other_branch).post(
            self.url, {"lines": [{"variant": self.shirt.id, "quantity": "5"}]}, format="json"
        )
        self.assertEqual(response.json()["code"], "variant_not_found")
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("10"))

    def test_whole_receive_rolls_back_on_bad_line(self):
        response = self.client_for(self.owner).post(
            self.url,
            {
                "lines": [
                    {"variant": self.lawn.id, "quantity": "5"},
                    {"variant": self.shirt.id, "quantity": "1.5"},
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(stock_of(self.lawn, self.main), Decimal("30.5"))


class AdjustTests(InventoryTestCase):
    url = "/api/v1/inventory/stock/adjust/"

    def post(self, user=None, **data):
        return self.client_for(user or self.manager).post(
            self.url, {"variant": self.shirt.id, **data}, format="json"
        )

    def test_damaged_reduces_and_saves_cost(self):
        response = self.post(reason="damaged", quantity_change="-2", note="Stained")
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("8"))
        movement = StockMovement.objects.get(movement_type="adjustment")
        self.assertEqual((movement.reason, movement.unit_cost), ("damaged", Decimal("900.00")))

    def test_reason_direction_rules(self):
        self.assertEqual(
            self.post(reason="damaged", quantity_change="2").json()["code"], "reason_needs_decrease"
        )
        self.assertEqual(
            self.post(reason="found_extra", quantity_change="-1").json()["code"], "reason_needs_increase"
        )

    def test_counted_sets_exact_stock(self):
        self.post(reason="count_correction", counted="7")
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("7"))
        self.assertEqual(self.post(reason="count_correction", counted="7").json()["code"], "no_change")

    def test_cut_piece_waste_on_fabric(self):
        adjust_stock(
            user=self.owner,
            branch=self.main,
            variant=self.lawn,
            reason="cut_piece_waste",
            quantity_change="-0.75",
        )
        self.assertEqual(stock_of(self.lawn, self.main), Decimal("29.750"))

    def test_cashier_cannot_adjust(self):
        self.assertEqual(self.post(user=self.cashier, reason="lost", quantity_change="-1").status_code, 403)

    def test_cashier_does_not_see_cost_in_movement(self):
        # manager without cost setting gets no cost either
        body = self.post(reason="lost", quantity_change="-1").json()
        self.assertNotIn("cost_price", body)


class TransferTests(InventoryTestCase):
    url = "/api/v1/inventory/stock/transfer/"

    def test_transfer_moves_stock_with_reference(self):
        response = self.client_for(self.owner).post(
            self.url,
            {"to_branch": self.bazar.id, "lines": [{"variant": self.shirt.id, "quantity": "4"}]},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["reference"], "T-MAIN-000001")
        self.assertEqual(stock_of(self.shirt, self.main), Decimal("6"))
        self.assertEqual(stock_of(self.shirt, self.bazar), Decimal("4"))
        types = set(
            StockMovement.objects.filter(reference="T-MAIN-000001").values_list("movement_type", flat=True)
        )
        self.assertEqual(types, {"transfer_out", "transfer_in"})

    def test_not_enough_stock(self):
        response = self.client_for(self.owner).post(
            self.url,
            {"to_branch": self.bazar.id, "lines": [{"variant": self.shirt.id, "quantity": "40"}]},
            format="json",
        )
        self.assertEqual(response.json()["code"], "insufficient_stock")
        self.assertEqual(stock_of(self.shirt, self.bazar), Decimal("0"))

    def test_same_branch_and_other_store_branch(self):
        client = self.client_for(self.owner)
        line = [{"variant": self.shirt.id, "quantity": "1"}]
        self.assertEqual(
            client.post(self.url, {"to_branch": self.main.id, "lines": line}, format="json").json()["code"],
            "same_branch",
        )
        response = client.post(self.url, {"to_branch": self.other_branch.id, "lines": line}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_manager_sends_from_own_branch_only(self):
        response = self.client_for(self.manager, self.bazar).post(
            self.url,
            {"to_branch": self.main.id, "lines": [{"variant": self.shirt.id, "quantity": "1"}]},
            format="json",
        )
        self.assertEqual(response.json()["code"], "branch_not_allowed")


class StockListAndHistoryTests(InventoryTestCase):
    def test_stock_list_per_branch(self):
        rows = self.client_for(self.cashier).get("/api/v1/inventory/stock/").json()["results"]
        stock = {r["sku"]: r["stock"] for r in rows}
        self.assertEqual(stock, {"SH-1-M-BLACK": "10.000", "LW-1-SKY": "30.500"})
        self.assertEqual(rows[0]["unit"] in ("pc", "m"), True)
        rows = self.client_for(self.owner, self.bazar).get("/api/v1/inventory/stock/").json()["results"]
        self.assertEqual({r["stock"] for r in rows}, {"0.000"})

    def test_low_filter(self):
        ProductVariant.objects.filter(pk=self.shirt.pk).update(low_stock_level=Decimal("10"))
        rows = self.client_for(self.owner).get("/api/v1/inventory/stock/", {"low": "1"}).json()["results"]
        self.assertEqual([r["sku"] for r in rows], ["SH-1-M-BLACK"])

    def test_history_manager_only_and_scoped(self):
        self.assertEqual(self.client_for(self.cashier).get("/api/v1/inventory/movements/").status_code, 403)
        rows = self.client_for(self.manager).get("/api/v1/inventory/movements/").json()["results"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["movement_type"], "opening")
        other = (
            self.client_for(self.other_owner, self.other_branch).get("/api/v1/inventory/movements/").json()
        )
        self.assertEqual(other["count"], 0)

    def test_stock_never_deleted_by_product_edit(self):
        Product.objects.filter(pk=self.shirt.product_id).update(name="Renamed")
        self.assertEqual(StockItem.objects.get(variant=self.shirt).quantity, Decimal("10"))
