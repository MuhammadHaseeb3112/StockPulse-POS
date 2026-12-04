"""Products, variants grid, SKU/barcode, cost hiding, unit rules, setup lists, tenancy."""

from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import Color, Product, ProductVariant, SizeSet, Unit
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user
from apps.inventory.models import StockItem, StockMovement
from apps.tenants.models import Store

URL = "/api/v1/catalog/products/"


def grid_payload(**extra):
    payload = {
        "name": "Wash & Wear Shirt",
        "article_no": "WW-101",
        "unit": None,
        "sale_price": "1800.00",
        "cost_price": "1100.00",
        "variants": [
            {"size": "M", "color": "White", "quantity": "10"},
            {"size": "M", "color": "Black", "quantity": "8", "sale_price": "2000.00"},
            {"size": "L", "color": "Navy Blue", "quantity": "3", "sale_price": "1800.00"},
        ],
    }
    payload.update(extra)
    return payload


class CatalogTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store("Faran")
        cls.main = make_branch(cls.store, "MAIN")
        cls.bazar = make_branch(cls.store, "BAZAR")
        cls.owner = make_user(cls.store, Role.OWNER, default_branch=cls.main)
        cls.manager = make_user(cls.store, Role.MANAGER, branches=[cls.main])
        cls.cashier = make_user(cls.store, Role.CASHIER, branches=[cls.main])
        cls.piece = Unit.objects.get(store=cls.store, short_name="pc")
        cls.meter = Unit.objects.get(store=cls.store, short_name="m")
        cls.other = make_store("Other")
        cls.other_owner = make_user(cls.other, Role.OWNER, branches=[make_branch(cls.other, "MAIN")])

    def create(self, user=None, **extra):
        client = api_client_for(user or self.owner)
        extra.setdefault("unit", self.piece.id)
        return client.post(URL, grid_payload(**extra), format="json", HTTP_X_BRANCH_ID=self.main.id)


class SeedTests(CatalogTestCase):
    def test_new_store_gets_units_and_size_sets(self):
        units = {u.short_name: u.allow_decimal for u in Unit.objects.filter(store=self.store)}
        self.assertEqual(units, {"pc": False, "m": True, "yd": True})
        names = set(SizeSet.objects.filter(store=self.store).values_list("name", flat=True))
        self.assertEqual(names, {"Shirt sizes", "Pant waist", "Kids age", "Fabric width"})

    def test_seed_runs_once(self):
        from apps.catalog.seed import seed_store_catalog

        seed_store_catalog(self.store)
        self.assertEqual(Unit.objects.filter(store=self.store).count(), 3)

    def test_each_store_has_its_own(self):
        Store.objects.create(name="Third")
        self.assertEqual(Unit.objects.filter(short_name="pc").count(), 3)


class CreateGridTests(CatalogTestCase):
    def test_grid_creates_variants_stock_and_colors(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual(len(body["variants"]), 3)
        by_key = {(v["size"], v["color"]): v for v in body["variants"]}
        black = by_key[("M", "Black")]
        self.assertEqual(black["sku"], "WW-101-M-BLACK")
        self.assertEqual(black["price"], "2000.00")
        self.assertEqual(black["sale_price"], "2000.00")
        self.assertEqual(black["stock"], "8.000")
        navy = by_key[("L", "Navy Blue")]
        self.assertIsNone(navy["sale_price"], "same as base is stored as null")
        self.assertEqual(navy["sku"], "WW-101-L-NAVYBLUE")
        self.assertRegex(navy["barcode"], r"^2\d{11}$")
        self.assertEqual(body["total_stock"], "21.000")
        self.assertEqual(body["price_min"], "1800.00")
        self.assertEqual(body["price_max"], "2000.00")
        self.assertTrue(body["unit_locked"])
        # opening stock is a movement in the current branch
        self.assertEqual(StockMovement.objects.filter(movement_type="opening", branch=self.main).count(), 3)
        self.assertEqual(
            set(Color.objects.filter(store=self.store).values_list("name", flat=True)),
            {"White", "Black", "Navy Blue"},
        )

    def test_existing_color_spelling_is_reused(self):
        Color.objects.create(store=self.store, name="Black")
        self.create(variants=[{"size": "S", "color": "black", "quantity": "1"}])
        self.assertEqual(ProductVariant.objects.get(store=self.store).color, "Black")
        self.assertEqual(Color.objects.filter(store=self.store).count(), 1)

    def test_no_sizes_makes_one_default_variant(self):
        response = self.create(variants=[])
        self.assertEqual(response.status_code, 201, response.json())
        variants = response.json()["variants"]
        self.assertEqual(len(variants), 1)
        self.assertEqual((variants[0]["size"], variants[0]["color"]), ("", ""))
        self.assertEqual(variants[0]["sku"], "WW-101")

    def test_article_generated_when_blank(self):
        body = self.create(article_no="").json()
        self.assertEqual(body["article_no"], "A-0001")

    def test_duplicate_article(self):
        self.create()
        response = self.create()
        self.assertEqual(response.json()["code"], "article_taken")

    def test_same_article_allowed_in_other_store(self):
        self.create()
        client = api_client_for(self.other_owner)
        unit = Unit.objects.get(store=self.other, short_name="pc")
        response = client.post(URL, grid_payload(unit=unit.id), format="json")
        self.assertEqual(response.status_code, 201, response.json())

    def test_duplicate_cell_rejected(self):
        response = self.create(
            variants=[
                {"size": "M", "color": "Red", "quantity": "1"},
                {"size": "m", "color": "red", "quantity": "2"},
            ]
        )
        self.assertEqual(response.json()["code"], "duplicate_variant")
        self.assertFalse(Product.objects.exists(), "whole product rolls back")

    def test_piece_needs_whole_numbers(self):
        response = self.create(variants=[{"size": "M", "color": "Red", "quantity": "1.5"}])
        self.assertEqual(response.json()["code"], "quantity_must_be_whole")
        self.assertFalse(Product.objects.exists())

    def test_meter_allows_decimals(self):
        response = api_client_for(self.owner).post(
            URL,
            {
                "name": "Lawn fabric",
                "unit": self.meter.id,
                "sale_price": "450",
                "variants": [{"size": "Large", "color": "Sky", "quantity": "25.5"}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["variants"][0]["stock"], "25.500")

    def test_category_default_unit_used(self):
        from apps.catalog.models import Category

        cat = Category.objects.create(store=self.store, name="Fabric", default_unit=self.meter)
        payload = grid_payload(category=cat.id, variants=[{"size": "", "color": "Red", "quantity": "2.5"}])
        payload.pop("unit")
        response = api_client_for(self.owner).post(URL, payload, format="json")
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["unit"]["short_name"], "m")

    def test_other_store_unit_or_category_refused(self):
        other_unit = Unit.objects.get(store=self.other, short_name="pc")
        response = api_client_for(self.owner).post(URL, grid_payload(unit=other_unit.id), format="json")
        self.assertEqual(response.json()["code"], "invalid_unit")

    def test_factory_barcode_and_uniqueness(self):
        response = self.create(
            variants=[{"size": "M", "color": "Red", "quantity": "1", "barcode": "8964000123456"}]
        )
        self.assertEqual(response.json()["variants"][0]["barcode"], "8964000123456")
        response = self.create(
            article_no="X-1",
            variants=[{"size": "M", "color": "Red", "quantity": "1", "barcode": "8964000123456"}],
        )
        self.assertEqual(response.json()["code"], "barcode_taken")

    def test_cashier_cannot_create(self):
        self.assertEqual(self.create(user=self.cashier).status_code, 403)


class CostHidingTests(CatalogTestCase):
    def setUp(self):
        self.product_id = self.create().json()["id"]

    def body(self, user):
        return api_client_for(user).get(f"{URL}{self.product_id}/", HTTP_X_BRANCH_ID=self.main.id).json()

    def test_owner_sees_cost(self):
        body = self.body(self.owner)
        self.assertEqual(body["cost_price"], "1100.00")
        self.assertEqual(body["variants"][0]["effective_cost"], "1100.00")
        self.assertIn("cost_missing", body)

    def test_cashier_never_sees_cost(self):
        text = str(self.body(self.cashier))
        self.assertNotIn("cost", text)
        variants = api_client_for(self.cashier).get("/api/v1/catalog/variants/").json()["results"]
        self.assertNotIn("cost_price", variants[0])
        stock = api_client_for(self.cashier).get("/api/v1/inventory/stock/").json()["results"]
        self.assertNotIn("cost_price", stock[0])

    def test_manager_follows_setting(self):
        self.assertNotIn("cost_price", self.body(self.manager))
        self.store.managers_can_see_cost = True
        self.store.save()
        self.assertEqual(self.body(self.manager)["cost_price"], "1100.00")

    def test_manager_cost_ignored_when_hidden(self):
        response = self.create(user=self.manager, article_no="M-1", cost_price="999.00")
        product = Product.objects.get(pk=response.json()["id"])
        self.assertIsNone(product.cost_price)
        api_client_for(self.manager).patch(f"{URL}{self.product_id}/", {"cost_price": "1.00"}, format="json")
        self.assertEqual(Product.objects.get(pk=self.product_id).cost_price, Decimal("1100.00"))

    def test_cost_missing_filter(self):
        self.create(article_no="NOCOST", cost_price=None)
        rows = api_client_for(self.owner).get(URL, {"cost_missing": "1"}).json()["results"]
        self.assertEqual([r["article_no"] for r in rows], ["NOCOST"])
        # cashier: filter ignored and no cost fields
        rows = api_client_for(self.cashier).get(URL, {"cost_missing": "1"}).json()["results"]
        self.assertEqual(len(rows), 2)

    def test_opening_movement_saves_cost(self):
        self.assertEqual(
            StockMovement.objects.filter(movement_type="opening").first().unit_cost, Decimal("1100.00")
        )


class UpdateTests(CatalogTestCase):
    def setUp(self):
        self.body = self.create().json()
        self.pid = self.body["id"]

    def patch(self, data, user=None):
        return api_client_for(user or self.owner).patch(f"{URL}{self.pid}/", data, format="json")

    def test_unit_locked_after_stock(self):
        response = self.patch({"unit": self.meter.id})
        self.assertEqual(response.json()["code"], "unit_locked")

    def test_unit_can_change_without_stock(self):
        body = self.create(article_no="NEW", variants=[{"size": "S", "color": "Red", "quantity": "0"}]).json()
        self.assertFalse(body["unit_locked"])
        response = api_client_for(self.owner).patch(
            f"{URL}{body['id']}/", {"unit": self.meter.id}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.json())

    def test_base_price_follows_to_variants_without_own(self):
        body = self.patch({"sale_price": "1900.00"}).json()
        prices = {(v["size"], v["color"]): v["price"] for v in body["variants"]}
        self.assertEqual(prices[("M", "White")], "1900.00")
        self.assertEqual(prices[("M", "Black")], "2000.00")

    def test_editing_never_changes_stock(self):
        self.patch({"name": "New name", "sale_price": "1.00"})
        self.assertEqual(sum(StockItem.objects.values_list("quantity", flat=True)), Decimal("21"))

    def test_add_variants_later(self):
        response = api_client_for(self.owner).post(
            f"{URL}{self.pid}/add-variants/",
            {"variants": [{"size": "XL", "color": "White", "quantity": "4"}]},
            format="json",
            HTTP_X_BRANCH_ID=self.main.id,
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(len(response.json()["variants"]), 4)
        response = api_client_for(self.owner).post(
            f"{URL}{self.pid}/add-variants/", {"variants": [{"size": "M", "color": "white"}]}, format="json"
        )
        self.assertEqual(response.json()["code"], "variant_exists")

    def test_variant_patch_sku_barcode_price(self):
        vid = self.body["variants"][0]["id"]
        other = self.body["variants"][1]
        url = f"/api/v1/catalog/variants/{vid}/"
        client = api_client_for(self.owner)
        self.assertEqual(client.patch(url, {"sku": other["sku"]}, format="json").json()["code"], "sku_taken")
        response = client.patch(
            url, {"sale_price": "1750", "low_stock_level": "2", "barcode": "ABC123"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["price"], "1750.00")
        self.assertEqual(response.json()["barcode"], "ABC123")

    def test_no_delete(self):
        self.assertEqual(api_client_for(self.owner).delete(f"{URL}{self.pid}/").status_code, 405)


class ListAndLookupTests(CatalogTestCase):
    def setUp(self):
        self.body = self.create().json()

    def test_search_by_sku_and_barcode(self):
        client = api_client_for(self.owner)
        self.assertEqual(client.get(URL, {"q": "navyblue"}).json()["count"], 1)
        barcode = self.body["variants"][0]["barcode"]
        self.assertEqual(client.get(URL, {"q": barcode}).json()["count"], 1)
        self.assertEqual(client.get(URL, {"q": "nothing"}).json()["count"], 0)

    def test_low_stock_filter_per_branch(self):
        client = api_client_for(self.owner)
        self.assertEqual(
            client.get(URL, {"low_stock": "1"}, HTTP_X_BRANCH_ID=self.main.id).json()["count"], 0
        )
        ProductVariant.objects.filter(sku="WW-101-L-NAVYBLUE").update(low_stock_level=Decimal("3"))
        self.assertEqual(
            client.get(URL, {"low_stock": "1"}, HTTP_X_BRANCH_ID=self.main.id).json()["count"], 1
        )
        # in BAZAR there is no stock at all -> everything is low (level 0 means only at 0)
        self.assertEqual(
            client.get(URL, {"low_stock": "1"}, HTTP_X_BRANCH_ID=self.bazar.id).json()["count"], 1
        )

    def test_stock_is_per_branch(self):
        body = api_client_for(self.owner).get(URL, HTTP_X_BRANCH_ID=self.bazar.id).json()["results"][0]
        self.assertEqual(body["total_stock"], "0.000")

    def test_lookup_by_barcode_and_sku(self):
        client = api_client_for(self.cashier)
        variant = self.body["variants"][0]
        response = client.get("/api/v1/catalog/variants/lookup/", {"code": variant["barcode"]})
        self.assertEqual(response.json()["sku"], variant["sku"])
        response = client.get("/api/v1/catalog/variants/lookup/", {"code": variant["sku"].lower()})
        self.assertEqual(response.json()["id"], variant["id"])
        self.assertEqual(client.get("/api/v1/catalog/variants/lookup/", {"code": "x"}).status_code, 404)

    def test_other_store_cannot_see(self):
        client = api_client_for(self.other_owner)
        self.assertEqual(client.get(URL).json()["count"], 0)
        self.assertEqual(client.get(f"{URL}{self.body['id']}/").status_code, 404)
        vid = self.body["variants"][0]["id"]
        self.assertEqual(
            client.patch(f"/api/v1/catalog/variants/{vid}/", {"sku": "X"}, format="json").status_code, 404
        )
        barcode = self.body["variants"][0]["barcode"]
        self.assertEqual(client.get("/api/v1/catalog/variants/lookup/", {"code": barcode}).status_code, 404)


class SetupListTests(CatalogTestCase):
    def test_cashier_reads_manager_writes(self):
        self.assertEqual(api_client_for(self.cashier).get("/api/v1/catalog/units/").status_code, 200)
        response = api_client_for(self.cashier).post(
            "/api/v1/catalog/brands/", {"name": "Junaid Jamshed"}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        response = api_client_for(self.manager).post(
            "/api/v1/catalog/brands/", {"name": "Junaid Jamshed"}, format="json"
        )
        self.assertEqual(response.status_code, 201)

    def test_names_unique_case_insensitive(self):
        client = api_client_for(self.owner)
        client.post("/api/v1/catalog/brands/", {"name": "Gul Ahmed"}, format="json")
        response = client.post("/api/v1/catalog/brands/", {"name": "gul ahmed"}, format="json")
        self.assertEqual(response.json()["code"], "name_taken")

    def test_custom_unit_and_decimal_lock(self):
        client = api_client_for(self.owner)
        unit = client.post(
            "/api/v1/catalog/units/",
            {"name": "Than", "short_name": "than", "allow_decimal": False},
            format="json",
        ).json()
        self.create(unit=unit["id"])
        response = client.patch(
            f"/api/v1/catalog/units/{unit['id']}/", {"allow_decimal": True}, format="json"
        )
        self.assertEqual(response.json()["code"], "unit_in_use")

    def test_size_set_values_cleaned(self):
        response = api_client_for(self.owner).post(
            "/api/v1/catalog/size-sets/", {"name": "Kurta", "values": [" 36 ", "38", "36", ""]}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["values"], ["36", "38"])

    def test_category_refs_must_be_own_store(self):
        other_unit = Unit.objects.get(store=self.other, short_name="m")
        response = api_client_for(self.owner).post(
            "/api/v1/catalog/categories/", {"name": "Lawn", "default_unit": other_unit.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_lists_are_per_store(self):
        rows = api_client_for(self.owner).get("/api/v1/catalog/size-sets/").json()
        self.assertEqual(len(rows), 4)
