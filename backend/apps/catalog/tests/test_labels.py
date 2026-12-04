"""Barcode label data: default copies, overrides, products, cost never shown, roles, tenancy."""

from decimal import Decimal

from apps.catalog.labels import default_copies
from apps.catalog.models import ProductVariant
from apps.catalog.tests.test_catalog import CatalogTestCase
from apps.core.tests.factories import api_client_for
from apps.tenants.models import Branch

LABELS = "/api/v1/catalog/labels/"


class LabelTests(CatalogTestCase):
    def setUp(self):
        self.product = self.create().json()
        self.variants = {(v["size"], v["color"]): v["id"] for v in self.product["variants"]}

    def post(self, data, user=None, branch=None):
        client = api_client_for(user or self.owner)
        return client.post(LABELS, data, format="json", HTTP_X_BRANCH_ID=(branch or self.main).id)

    def test_copies_default_to_stock_for_pieces(self):
        white = self.variants[("M", "White")]
        body = self.post({"lines": [{"variant": white}]}).json()
        line = body["lines"][0]
        self.assertEqual(line["copies"], 10)
        self.assertEqual(line["price"], "1800.00")
        self.assertEqual(line["barcode"], ProductVariant.objects.get(pk=white).barcode)
        self.assertEqual(body["store_name"], self.store.name)
        self.assertEqual(body["label_mode"], "a4_sheet")
        self.assertNotIn("cost_price", line)
        self.assertNotIn("effective_cost", line)

    def test_copies_follow_current_branch_and_never_negative(self):
        white = self.variants[("M", "White")]
        body = self.post({"lines": [{"variant": white}]}, branch=self.bazar).json()
        self.assertEqual(body["lines"][0]["copies"], 0)

    def test_meter_defaults_to_one_label(self):
        product = self.create(
            unit=self.meter.id,
            article_no="LAWN-1",
            variants=[{"size": "", "color": "Red", "quantity": "37.5"}],
        ).json()
        body = self.post({"products": [product["id"]]}).json()
        self.assertEqual(body["lines"][0]["copies"], 1)
        self.assertEqual(body["lines"][0]["unit"], "m")
        self.assertTrue(body["lines"][0]["allow_decimal"])

    def test_copies_override_and_zero(self):
        white, black = self.variants[("M", "White")], self.variants[("M", "Black")]
        body = self.post({"lines": [{"variant": white, "copies": 3}, {"variant": black, "copies": 0}]}).json()
        self.assertEqual([line["copies"] for line in body["lines"]], [3, 0])

    def test_whole_product_skips_turned_off_variants(self):
        navy = self.variants[("L", "Navy Blue")]
        ProductVariant.objects.filter(pk=navy).update(is_active=False)
        body = self.post({"products": [self.product["id"]]}).json()
        self.assertEqual({line["variant"] for line in body["lines"]}, set(self.variants.values()) - {navy})

    def test_variant_and_product_are_not_repeated(self):
        white = self.variants[("M", "White")]
        body = self.post(
            {"lines": [{"variant": white, "copies": 2}], "products": [self.product["id"]]}
        ).json()
        self.assertEqual(len(body["lines"]), 3)
        self.assertEqual(body["lines"][0]["copies"], 2)

    def test_sku_only_when_setting_on(self):
        white = self.variants[("M", "White")]
        self.assertEqual(self.post({"lines": [{"variant": white}]}).json()["lines"][0]["sku"], "")
        self.store.label_show_sku = True
        self.store.save()
        self.assertEqual(
            self.post({"lines": [{"variant": white}]}).json()["lines"][0]["sku"], "WW-101-M-WHITE"
        )

    def test_default_copies_rules(self):
        white = ProductVariant.objects.select_related("product__unit").get(pk=self.variants[("M", "White")])
        self.assertEqual(default_copies(white, Decimal("7")), 7)
        self.assertEqual(default_copies(white, Decimal("-2")), 0)
        self.assertEqual(default_copies(white, None), 0)
        white.product.unit = self.meter
        self.assertEqual(default_copies(white, Decimal("37.5")), 1)

    def test_empty_request(self):
        response = self.post({})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "empty_lines")

    def test_other_store_variant_not_found(self):
        response = self.post(
            {"lines": [{"variant": self.variants[("M", "White")]}]},
            user=self.other_owner,
            branch=Branch.objects.filter(store=self.other).first(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "variant_not_found")

    def test_cashier_cannot_print(self):
        response = self.post({"lines": [{"variant": self.variants[("M", "White")]}]}, user=self.cashier)
        self.assertEqual(response.status_code, 403)

    def test_manager_can_print(self):
        response = self.post({"lines": [{"variant": self.variants[("M", "White")]}]}, user=self.manager)
        self.assertEqual(response.status_code, 200)

    def test_too_many_copies_rejected(self):
        response = self.post({"lines": [{"variant": self.variants[("M", "White")], "copies": 501}]})
        self.assertEqual(response.status_code, 400)
