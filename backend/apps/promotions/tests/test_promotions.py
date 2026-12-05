"""Promotions: target matching, best price, dates, branches, billing, API rules and tenancy."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.catalog.models import Brand, Category, Unit
from apps.catalog.services import create_product_with_variants
from apps.core.tests.factories import make_branch
from apps.promotions.models import Promotion, PromotionBranch, PromotionTarget, PromoType
from apps.promotions.selectors import PromotionFinder, unit_discount
from apps.sales.models import SaleItem
from apps.sales.tests.base import SALES, BillingTestCase

PROMOS = "/api/v1/promotions/"


def ago(**kw):
    return timezone.now() - timedelta(**kw)


def later(**kw):
    return timezone.now() + timedelta(**kw)


class PromoTestCase(BillingTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        piece = Unit.objects.get(store=cls.store, short_name="pc")
        cls.men = Category.objects.create(store=cls.store, name="Men")
        cls.shirts = Category.objects.create(store=cls.store, name="Shirts", parent=cls.men)
        cls.kurtas = Category.objects.create(store=cls.store, name="Kurtas")
        cls.brand = Brand.objects.create(store=cls.store, name="Khaadi")
        cls.ww = create_product_with_variants(
            user=cls.owner,
            branch=cls.main,
            data={
                "name": "Wash and Wear",
                "article_no": "WW-101",
                "unit": piece.id,
                "category": cls.shirts.id,
                "brand": cls.brand.id,
                "sale_price": "2000",
                "cost_price": "1200",
                "variants": [
                    {"size": "L", "color": "Black", "quantity": "10"},
                    {"size": "L", "color": "Orange", "quantity": "10"},
                    {"size": "M", "color": "Orange", "quantity": "10"},
                ],
            },
        )
        cls.l_black = cls.ww.variants.get(size="L", color="Black")
        cls.l_orange = cls.ww.variants.get(size="L", color="Orange")
        cls.m_orange = cls.ww.variants.get(size="M", color="Orange")
        cls.kurta = create_product_with_variants(
            user=cls.owner,
            branch=cls.main,
            data={
                "name": "Kurta",
                "article_no": "KR-1",
                "unit": piece.id,
                "category": cls.kurtas.id,
                "sale_price": "3000",
                "variants": [{"size": "L", "color": "White", "quantity": "5"}],
            },
        ).variants.get()

    def promo(self, promo_type=PromoType.PERCENT, value="20", targets=({"category": None},), **kw):
        promotion = Promotion.objects.create(
            store=kw.pop("store", self.store),
            name=kw.pop("name", "Eid Sale"),
            promo_type=promo_type,
            value=Decimal(value),
            starts_at=kw.pop("starts_at", ago(days=1)),
            ends_at=kw.pop("ends_at", later(days=5)),
            **kw,
        )
        for row in targets:
            PromotionTarget.objects.create(promotion=promotion, **row)
        return promotion

    def best(self, variant, branch=None, at=None):
        return PromotionFinder(self.store, branch or self.main, at).best(variant)


class DiscountMathTests(PromoTestCase):
    def test_types(self):
        p = Promotion(promo_type=PromoType.PERCENT, value=Decimal("20"))
        self.assertEqual(unit_discount(p, Decimal("2000")), Decimal("400.00"))
        p = Promotion(promo_type=PromoType.PERCENT, value=Decimal("12.5"))
        self.assertEqual(unit_discount(p, Decimal("999")), Decimal("124.88"))
        p = Promotion(promo_type=PromoType.AMOUNT_OFF, value=Decimal("300"))
        self.assertEqual(unit_discount(p, Decimal("2000")), Decimal("300.00"))
        self.assertEqual(unit_discount(p, Decimal("250")), Decimal("250.00"))  # never below zero price
        p = Promotion(promo_type=PromoType.FIXED_PRICE, value=Decimal("1500"))
        self.assertEqual(unit_discount(p, Decimal("2000")), Decimal("500.00"))
        self.assertEqual(
            unit_discount(p, Decimal("1200")), Decimal("0.00")
        )  # fixed price above list: no sale


class MatchingTests(PromoTestCase):
    def test_category_matches_sub_categories(self):
        self.promo(targets=[{"category": self.men}])
        self.assertEqual(self.best(self.l_black).discount, Decimal("400.00"))
        self.assertIsNone(self.best(self.kurta))

    def test_product_and_color_must_both_match(self):
        self.promo(targets=[{"product": self.ww, "color": "orange"}])
        self.assertIsNotNone(self.best(self.l_orange))
        self.assertIsNotNone(self.best(self.m_orange))
        self.assertIsNone(self.best(self.l_black))

    def test_variant_brand_size_rows(self):
        self.promo(targets=[{"variant": self.l_black}])
        self.assertIsNotNone(self.best(self.l_black))
        self.assertIsNone(self.best(self.l_orange))
        Promotion.objects.all().delete()
        self.promo(targets=[{"brand": self.brand, "size": "M"}])
        self.assertIsNotNone(self.best(self.m_orange))
        self.assertIsNone(self.best(self.l_orange))
        self.assertIsNone(self.best(self.kurta))

    def test_any_row_can_match(self):
        self.promo(targets=[{"variant": self.l_black}, {"category": self.kurtas}])
        self.assertIsNotNone(self.best(self.l_black))
        self.assertIsNotNone(self.best(self.kurta))
        self.assertIsNone(self.best(self.m_orange))


class BestPriceTests(PromoTestCase):
    def test_lowest_price_wins_no_stacking(self):
        self.promo(name="20% off", targets=[{"category": self.shirts}])
        self.promo(
            name="Rs 500 off", promo_type=PromoType.AMOUNT_OFF, value="500", targets=[{"product": self.ww}]
        )
        self.promo(
            name="Fixed 1800", promo_type=PromoType.FIXED_PRICE, value="1800", targets=[{"color": "Black"}]
        )
        found = self.best(self.l_black)
        self.assertEqual(found.promotion.name, "Rs 500 off")
        self.assertEqual(found.price, Decimal("1500.00"))

    def test_dates_and_off_switch(self):
        self.promo(
            name="Ended", ends_at=ago(minutes=1), starts_at=ago(days=3), targets=[{"product": self.ww}]
        )
        self.promo(
            name="Upcoming", starts_at=later(days=1), ends_at=later(days=2), targets=[{"product": self.ww}]
        )
        self.promo(name="Off", is_active=False, targets=[{"product": self.ww}])
        self.assertIsNone(self.best(self.l_black))
        self.assertEqual(self.best(self.l_black, at=later(days=1, hours=1)).promotion.name, "Upcoming")

    def test_selected_branches_only(self):
        promotion = self.promo(all_branches=False, targets=[{"product": self.ww}])
        PromotionBranch.objects.create(promotion=promotion, branch=self.bazar)
        self.assertIsNone(self.best(self.l_black, branch=self.main))
        self.assertIsNotNone(self.best(self.l_black, branch=self.bazar))

    def test_other_store_promotion_never_used(self):
        self.promo(store=self.other, targets=[{"color": "Black"}])
        self.assertIsNone(self.best(self.l_black))


class BillingWithPromotionTests(PromoTestCase):
    def test_sale_uses_promotion_and_saves_it(self):
        promotion = self.promo(targets=[{"product": self.ww}])
        r = self.sell(
            items=[
                {"variant": self.l_black.id, "quantity": "2"},
                {"variant": self.kurta.id, "quantity": "1"},
            ],
            payments=[{"method": "cash", "amount": "6200"}],
        )
        self.assertEqual(r.status_code, 201, r.json())
        bill = r.json()
        self.assertEqual(bill["subtotal"], "7000.00")
        self.assertEqual(bill["promotion_discount"], "800.00")
        self.assertEqual(bill["total"], "6200.00")
        line = bill["items"][0]
        self.assertEqual((line["promotion"], line["promotion_name"]), (promotion.id, "Eid Sale"))
        self.assertEqual((line["promotion_discount"], line["line_total"]), ("800.00", "3200.00"))
        self.assertIsNone(bill["items"][1]["promotion"])
        self.assertEqual(SaleItem.objects.get(variant=self.l_black).promotion, promotion)

    def test_bill_keeps_promotion_after_it_changes(self):
        promotion = self.promo(targets=[{"product": self.ww}])
        r = self.sell(
            items=[{"variant": self.l_black.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "1600"}],
        )
        promotion.name, promotion.value = "Changed", Decimal("50")
        promotion.save()
        bill = self.client_for().get(f"{SALES}{r.json()['id']}/").json()
        self.assertEqual((bill["items"][0]["promotion_name"], bill["total"]), ("Eid Sale", "1600.00"))

    def test_meter_promotion_per_meter(self):
        self.promo(promo_type=PromoType.AMOUNT_OFF, value="50", targets=[{"variant": self.lawn}])
        r = self.sell(
            items=[{"variant": self.lawn.id, "quantity": "2.5"}],
            payments=[{"method": "cash", "amount": "875"}],
        )
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual((r.json()["promotion_discount"], r.json()["total"]), ("125.00", "875.00"))

    def test_quote_shows_promotion(self):
        promotion = self.promo(targets=[{"product": self.ww}])
        r = self.client_for().post(
            f"{SALES}quote/", {"items": [{"variant": self.l_black.id, "quantity": "1"}]}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["lines"][0]["promotion"], promotion.id)
        self.assertEqual(r.json()["total"], "1600.00")

    def test_no_manual_discount_on_promotion_unless_allowed(self):
        self.promo(targets=[{"product": self.ww}])
        items = [{"variant": self.l_black.id, "quantity": "1", "manual_discount": "100"}]
        r = self.sell(user=self.owner, items=items, payments=[{"method": "cash", "amount": "1500"}])
        self.assertEqual(r.json()["code"], "discount_on_promotion")
        self.store.allow_manual_discount_on_promo = True
        self.store.save()
        r = self.sell(user=self.owner, items=items, payments=[{"method": "cash", "amount": "1500"}])
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(r.json()["total"], "1500.00")

    def test_return_refunds_promotion_price(self):
        self.promo(targets=[{"product": self.ww}])
        bill = self.sell(
            items=[{"variant": self.l_black.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "1600"}],
        ).json()
        r = self.client_for().post(
            "/api/v1/returns/preview/",
            {
                "sale": bill["id"],
                "items": [{"sale_item": bill["items"][0]["id"], "quantity": "1", "condition": "restock"}],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["refund_total"], "1600.00")


class PromotionApiTests(PromoTestCase):
    def payload(self, **kw):
        data = {
            "name": "Eid Sale",
            "promo_type": "percent",
            "value": "20",
            "starts_at": ago(hours=1).isoformat(),
            "ends_at": later(days=7).isoformat(),
            "targets": [{"category": self.shirts.id}, {"product": self.ww.id, "color": " Orange "}],
        }
        data.update(kw)
        return data

    def test_manager_creates_and_lists(self):
        client = self.client_for(self.manager)
        r = client.post(PROMOS, self.payload(), format="json")
        self.assertEqual(r.status_code, 201, r.json())
        body = r.json()
        self.assertEqual((body["status"], body["all_branches"], len(body["targets"])), ("running", True, 2))
        self.assertEqual(body["targets"][0]["label"], "Shirts")
        self.assertEqual(body["targets"][1]["color"], "Orange")
        self.assertEqual(Promotion.objects.get().created_by, self.manager)
        listed = client.get(PROMOS, {"status": "running"}).json()
        self.assertEqual(listed["count"], 1)
        self.assertEqual(client.get(PROMOS, {"status": "upcoming"}).json()["count"], 0)

    def test_cashier_cannot_manage(self):
        client = self.client_for(self.cashier)
        self.assertEqual(client.get(PROMOS).status_code, 403)
        self.assertEqual(client.post(PROMOS, self.payload(), format="json").status_code, 403)

    def test_validation(self):
        client = self.client_for(self.owner)
        cases = [
            (self.payload(targets=[]), "targets_required"),
            (self.payload(targets=[{"size": " "}]), "empty_target"),
            (self.payload(value="120"), "bad_value"),
            (self.payload(value="0"), "bad_value"),
            (self.payload(ends_at=ago(days=2).isoformat()), "bad_dates"),
            (self.payload(all_branches=False), "branches_required"),
            (self.payload(all_branches=False, branches=[self.other_branch.id]), "invalid_branch"),
            (
                self.payload(targets=[{"variant": self.kurta.id, "product": self.ww.id}]),
                "variant_not_in_product",
            ),
        ]
        for data, code in cases:
            with self.subTest(code=code):
                r = client.post(PROMOS, data, format="json")
                self.assertEqual(r.status_code, 400)
                self.assertEqual(r.json()["code"], code)
        self.assertFalse(Promotion.objects.exists())

    def test_other_store_ids_are_refused(self):
        other_category = Category.objects.create(store=self.other, name="Shirts")
        r = self.client_for(self.owner).post(
            PROMOS, self.payload(targets=[{"category": other_category.id}]), format="json"
        )
        self.assertEqual(r.json()["code"], "invalid_category")

    def test_patch_replaces_targets_and_branches(self):
        client = self.client_for(self.owner)
        pid = client.post(PROMOS, self.payload(), format="json").json()["id"]
        r = client.patch(
            f"{PROMOS}{pid}/",
            {"targets": [{"variant": self.l_black.id}], "all_branches": False, "branches": [self.bazar.id]},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        self.assertEqual(body["targets"][0]["variant_sku"], self.l_black.sku)
        self.assertEqual([b["id"] for b in body["branches"]], [self.bazar.id])
        r = client.patch(f"{PROMOS}{pid}/", {"is_active": False, "value": "30"}, format="json")
        self.assertEqual(
            (r.json()["status"], r.json()["value"], len(r.json()["targets"])), ("off", "30.00", 1)
        )
        self.assertEqual(client.delete(f"{PROMOS}{pid}/").status_code, 405)

    def test_other_store_cannot_see_or_change(self):
        promotion = self.promo(targets=[{"product": self.ww}])
        client = self.client_for(self.other_owner, branch=self.other_branch)
        self.assertEqual(client.get(PROMOS).json()["count"], 0)
        self.assertEqual(client.get(f"{PROMOS}{promotion.id}/").status_code, 404)
        self.assertEqual(
            client.patch(f"{PROMOS}{promotion.id}/", {"value": "90"}, format="json").status_code, 404
        )

    def test_preview_for_cashier(self):
        self.promo(promo_type=PromoType.FIXED_PRICE, value="1499", targets=[{"product": self.ww}])
        client = self.client_for(self.cashier)
        r = client.get(f"{PROMOS}preview/", {"variant": self.l_black.id})
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        self.assertEqual(
            (body["list_price"], body["discount"], body["price"]), ("2000.00", "501.00", "1499.00")
        )
        self.assertEqual(body["promotion"]["name"], "Eid Sale")
        none = client.get(f"{PROMOS}preview/", {"variant": self.kurta.id}).json()
        self.assertIsNone(none["promotion"])
        self.assertEqual(none["price"], "3000.00")
        self.assertEqual(
            client.get(f"{PROMOS}preview/", {"variant": self.other_branch.id + 99999}).status_code, 404
        )
        self.assertEqual(
            client.get(
                f"{PROMOS}preview/", {"variant": self.l_black.id, "at": later(days=1).isoformat()}
            ).status_code,
            403,
        )

    def test_items_list(self):
        promotion = self.promo(targets=[{"product": self.ww, "color": "Orange"}, {"category": self.kurtas}])
        r = self.client_for(self.owner).get(f"{PROMOS}{promotion.id}/items/")
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        self.assertEqual(body["count"], 3)
        prices = {row["sku"]: row["price"] for row in body["items"]}
        self.assertEqual(prices[self.l_orange.sku], "1600.00")
        self.assertEqual(prices[self.kurta.sku], "2400.00")


class NewBranchPromotionTests(PromoTestCase):
    def test_all_branches_includes_new_branch(self):
        self.promo(targets=[{"product": self.ww}])
        new_branch = make_branch(self.store, "NEW")
        self.assertIsNotNone(self.best(self.l_black, branch=new_branch))
