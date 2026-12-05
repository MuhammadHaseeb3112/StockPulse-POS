"""Dashboard: accrual totals, udhaar given/recovered, returns, voids, branches, due list, tenancy."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.catalog.models import Category
from apps.customers.models import Customer
from apps.customers.services import receive_payment
from apps.inventory.services import receive_stock
from apps.sales.models import Sale
from apps.sales.tests.base import SALES, BillingTestCase

DASH = "/api/v1/reports/dashboard/"


def today():
    return timezone.localdate()


class DashboardTestCase(BillingTestCase):
    def setUp(self):
        # Cash bill: 2 shirts = 3000, customer gives 3500, 500 change.
        self.cash_bill = self.sell(
            payments=[{"method": "cash", "amount": "3500"}], change_confirmed=True
        ).json()
        # Udhaar bill: 2.5 m lawn = 1000, 400 by JazzCash, 600 udhaar due today.
        self.credit_bill = self.sell(
            user=self.manager,
            items=[{"variant": self.lawn.id, "quantity": "2.5"}],
            payments=[{"method": "jazzcash", "account": self.jazz.id, "amount": "400"}],
            customer_name="Asif",
            customer_phone="03001234567",
            due_date=today().isoformat(),
        ).json()
        self.customer = Customer.objects.get(phone="03001234567")

    def dash(self, user=None, at=None, **params):
        """`at` = working branch (X-Branch-Id); params go to the query string."""
        return self.client_for(user or self.owner, at).get(DASH, params)


class TodayTests(DashboardTestCase):
    def test_today_cards(self):
        r = self.dash()
        self.assertEqual(r.status_code, 200, r.json())
        t = r.json()["today"]
        self.assertEqual((t["sales"], t["bills"]), ("4000.00", 2))
        self.assertEqual(t["received_at_billing"], "3400.00")
        self.assertEqual(t["udhaar_given"], "600.00")
        self.assertEqual((t["udhaar_recovered"], t["money_in"]), ("0.00", "3400.00"))
        self.assertEqual(r.json()["market_udhaar"], {"amount": "600.00", "customers": 1})
        self.assertEqual(r.json()["scope"], "branch")

    def test_returns_and_recovered_and_void(self):
        item = self.cash_bill["items"][0]
        ret = self.client_for().post(
            "/api/v1/returns/",
            {
                "sale": self.cash_bill["id"],
                "items": [{"sale_item": item["id"], "quantity": "1", "condition": "restock"}],
                "refund_method": "cash",
            },
            format="json",
        )
        self.assertEqual(ret.status_code, 201, ret.json())
        receive_payment(
            user=self.owner, branch=self.main, customer=self.customer, amount="200", method="cash"
        )
        voided = self.sell(user=self.manager, payments=[{"method": "cash", "amount": "3000"}]).json()
        v = self.client_for(self.manager).post(f"{SALES}{voided['id']}/void/", {"reason": "Wrong item"})
        self.assertEqual(v.status_code, 200, v.json())

        t = self.dash().json()["today"]
        self.assertEqual((t["sales"], t["bills"], t["voided_count"]), ("4000.00", 2, 1))
        self.assertEqual((t["returns"], t["returns_count"], t["net_sales"]), ("1500.00", 1, "2500.00"))
        self.assertEqual(t["udhaar_recovered"], "200.00")
        self.assertEqual(t["money_in"], "3600.00")  # recovered money is money in, not a sale
        self.assertEqual(self.dash().json()["market_udhaar"]["amount"], "400.00")

    def test_voucher_is_not_new_money(self):
        item = self.cash_bill["items"][0]
        ret = (
            self.client_for()
            .post(
                "/api/v1/returns/",
                {
                    "sale": self.cash_bill["id"],
                    "items": [{"sale_item": item["id"], "quantity": "1", "condition": "restock"}],
                    "refund_method": "voucher",
                },
                format="json",
            )
            .json()
        )
        code = ret["voucher"]["code"] if isinstance(ret.get("voucher"), dict) else ret["voucher_code"]
        r = self.sell(
            payments=[{"method": "voucher", "voucher_code": code, "amount": "1500"}],
            items=[{"variant": self.shirt.id, "quantity": "1"}],
        )
        self.assertEqual(r.status_code, 201, r.json())
        t = self.dash().json()["today"]
        self.assertEqual(t["sales"], "5500.00")
        self.assertEqual(t["received_at_billing"], "4900.00")
        self.assertEqual(t["money_in"], "3400.00")


class ScopeTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        receive_stock(user=self.owner, branch=self.bazar, lines=[{"variant": self.lawn.id, "quantity": "5"}])
        r = self.sell(
            user=self.owner,
            branch=self.bazar,
            items=[{"variant": self.lawn.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "400"}],
        )
        self.assertEqual(r.status_code, 201, r.json())

    def test_branch_and_all(self):
        self.assertEqual(self.dash().json()["today"]["sales"], "4000.00")
        self.assertEqual(self.dash(at=self.bazar).json()["today"]["sales"], "400.00")
        all_branches = self.dash(branch="all").json()
        self.assertEqual((all_branches["scope"], all_branches["today"]["sales"]), ("all", "4400.00"))
        self.assertEqual(len(all_branches["branches"]), 2)

    def test_manager_all_means_own_branches(self):
        r = self.dash(user=self.manager, branch="all").json()
        self.assertEqual(r["today"]["sales"], "4000.00")
        self.assertEqual([b["code"] for b in r["branches"]], ["MAIN"])

    def test_roles_and_tenancy(self):
        self.assertEqual(self.dash(user=self.cashier).status_code, 403)
        other = self.client_for(self.other_owner, self.other_branch).get(DASH, {"branch": "all"}).json()
        self.assertEqual((other["today"]["sales"], other["market_udhaar"]["amount"]), ("0.00", "0.00"))
        self.assertEqual(other["due"]["bills"], [])
        r = self.client_for(self.other_owner, self.main).get(DASH)
        self.assertEqual(r.status_code, 403)


class DueAndChartTests(DashboardTestCase):
    def test_due_today_and_overdue(self):
        old = self.sell(
            user=self.manager,
            items=[{"variant": self.shirt.id, "quantity": "1"}],
            payments=[],
            customer=self.customer.id,
            due_date=today().isoformat(),
        ).json()
        Sale.objects.filter(pk=old["id"]).update(
            created_at=timezone.now() - timedelta(days=3), due_date=today() - timedelta(days=2)
        )
        due = self.dash().json()["due"]
        self.assertEqual((due["today_count"], due["today_amount"]), (1, "600.00"))
        self.assertEqual((due["overdue_count"], due["overdue_amount"]), (1, "1500.00"))
        self.assertEqual([b["number"] for b in due["bills"]], [old["number"], self.credit_bill["number"]])

    def test_series_and_top_categories(self):
        shirts = Category.objects.create(store=self.store, name="Shirts")
        self.shirt.product.category = shirts
        self.shirt.product.save()
        old = self.sell(
            items=[{"variant": self.shirt.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "1500"}],
        ).json()
        Sale.objects.filter(pk=old["id"]).update(created_at=timezone.now() - timedelta(days=2))

        body = self.dash().json()
        series = body["series"]
        self.assertEqual(len(series), 7)
        self.assertEqual(
            series[-1],
            {"date": today().isoformat(), "sales": "4000.00", "returns": "0.00", "net_sales": "4000.00"},
        )
        self.assertEqual(series[-3]["sales"], "1500.00")
        self.assertEqual(body["yesterday"]["sales"], "0.00")
        cats = {c["name"]: c["sales"] for c in body["top_categories"]}
        self.assertEqual(cats, {"Shirts": "4500.00", "No category": "1000.00"})
        self.assertEqual(body["top_categories"][0]["name"], "Shirts")
        self.assertEqual(len(self.dash(days="30").json()["series"]), 30)

    def test_low_stock(self):
        self.shirt.low_stock_level = Decimal("8")
        self.shirt.save()
        self.assertEqual(self.dash().json()["low_stock"], 1)  # 8 shirts left after the first bill
