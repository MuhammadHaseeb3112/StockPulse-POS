"""Udhaar outstanding, profit, voided bills and adjustments reports."""

from datetime import timedelta

from django.utils import timezone

from apps.catalog.models import Category
from apps.inventory.services import adjust_stock
from apps.reports.tests.test_dashboard import DashboardTestCase, today
from apps.sales.models import Sale
from apps.sales.tests.base import SALES

R = "/api/v1/reports/"


def ret(case, bill, condition, quantity="1", refund_method="cash"):
    item = bill["items"][0]
    r = case.client_for().post(
        "/api/v1/returns/",
        {
            "sale": bill["id"],
            "items": [{"sale_item": item["id"], "quantity": quantity, "condition": condition}],
            "refund_method": refund_method,
        },
        format="json",
    )
    case.assertEqual(r.status_code, 201, r.json())
    return r.json()


class UdhaarReportTests(DashboardTestCase):
    """setUp has a 600 udhaar bill due today for Asif."""

    def setUp(self):
        super().setUp()
        old = self.sell(
            user=self.manager,
            items=[{"variant": self.shirt.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "500"}],
            customer_name="Bilal",
            customer_phone="03111111111",
            due_date=today().isoformat(),
        ).json()
        Sale.objects.filter(pk=old["id"]).update(
            created_at=timezone.now() - timedelta(days=50), due_date=today() - timedelta(days=40)
        )
        self.old = old

    def report(self, user=None, **params):
        return self.client_for(user or self.manager).get(f"{R}udhaar/", params)

    def test_customers_bills_and_aging(self):
        r = self.report()
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        self.assertEqual(body["total"], {"amount": "1600.00", "bills": 2, "customers": 2})
        first = body["customers"][0]
        self.assertEqual((first["name"], first["balance"], first["max_days_late"]), ("Bilal", "1000.00", 40))
        self.assertEqual(first["bills"][0]["number"], self.old["number"])
        aging = {a["key"]: (a["bills"], a["amount"]) for a in body["aging"]}
        self.assertEqual(aging["due_today"], (1, "600.00"))
        self.assertEqual(aging["late_31_60"], (1, "1000.00"))
        self.assertEqual(aging["not_due"], (0, "0.00"))

    def test_filters(self):
        self.assertEqual(self.report(status="overdue").json()["total"]["amount"], "1000.00")
        self.assertEqual(self.report(status="due_today").json()["customers"][0]["name"], "Asif")
        self.assertEqual(self.report(q="0300123").json()["total"]["bills"], 1)
        self.assertEqual(self.report(status="soon").json()["code"], "bad_status")

    def test_paid_bills_leave_and_roles(self):
        from apps.customers.services import receive_payment

        receive_payment(
            user=self.owner, branch=self.main, customer=self.customer, amount="600", method="cash"
        )
        self.assertEqual(self.report().json()["total"]["customers"], 1)
        self.assertEqual(self.report(user=self.cashier).status_code, 403)
        other = self.client_for(self.other_owner, self.other_branch).get(f"{R}udhaar/").json()
        self.assertEqual(other["customers"], [])


class ProfitReportTests(DashboardTestCase):
    """Cash bill: 2 shirts 3,000 (cost 900 each). Udhaar bill: 2.5 m lawn 1,000 (no cost)."""

    def profit(self, user=None, **params):
        return self.client_for(user or self.owner).get(f"{R}profit/", params)

    def test_gross_profit_and_missing_cost(self):
        r = self.profit()
        self.assertEqual(r.status_code, 200, r.json())
        t = r.json()["total"]
        self.assertEqual((t["sales"], t["net_sales"], t["cogs"]), ("4000.00", "4000.00", "1800.00"))
        self.assertEqual((t["gross_profit"], t["margin"]), ("1200.00", "40.0"))
        self.assertEqual((t["missing_cost_lines"], t["missing_cost_sales"]), (1, "1000.00"))
        self.assertEqual((t["stock_loss"], t["net_profit"]), ("0.00", "1200.00"))

    def test_returns_and_stock_loss(self):
        ret(self, self.cash_bill, "restock")
        t = self.profit().json()["total"]
        self.assertEqual(
            (t["returns"], t["net_sales"], t["cogs"], t["gross_profit"]),
            ("1500.00", "2500.00", "900.00", "600.00"),
        )
        ret(self, self.cash_bill, "damaged")
        adjust_stock(
            user=self.owner, branch=self.main, variant=self.shirt, reason="lost", quantity_change="-2"
        )
        adjust_stock(
            user=self.owner, branch=self.main, variant=self.shirt, reason="found_extra", quantity_change="1"
        )
        body = self.profit().json()
        t = body["total"]
        self.assertEqual((t["cogs"], t["gross_profit"]), ("0.00", "0.00"))
        self.assertEqual(body["stock_loss"]["damaged_returns"], "900.00")
        self.assertEqual(body["stock_loss"]["adjustments"], "1800.00")
        self.assertEqual(
            body["stock_loss"]["by_reason"],
            [{"reason": "lost", "label": "Lost / theft", "amount": "1800.00"}],
        )
        self.assertEqual(body["stock_loss"]["count_difference"], "900.00")
        self.assertEqual((t["stock_loss"], t["net_profit"]), ("2700.00", "-2700.00"))

    def test_groups(self):
        shirts = Category.objects.create(store=self.store, name="Shirts")
        self.shirt.product.category = shirts
        self.shirt.product.save()
        rows = {r["label"]: r for r in self.profit(group_by="category").json()["rows"]}
        self.assertEqual(rows["Shirts"]["gross_profit"], "1200.00")
        self.assertEqual(
            (rows["No category"]["sales"], rows["No category"]["missing_cost_lines"]), ("1000.00", 1)
        )
        days = self.profit(group_by="day").json()["rows"]
        self.assertEqual([d["key"] for d in days], [today().isoformat()])
        self.assertEqual(len(self.profit(group_by="cashier").json()["rows"]), 2)
        self.assertEqual(self.profit(group_by="product").json()["rows"][0]["label"], "Shirt")
        self.assertEqual(self.profit(group_by="colour").json()["code"], "bad_group_by")

    def test_dates_branches_and_roles(self):
        old = today() - timedelta(days=40)
        self.assertEqual(
            self.profit(**{"from": old.isoformat(), "to": (old + timedelta(days=1)).isoformat()}).json()[
                "total"
            ]["sales"],
            "0.00",
        )
        self.assertEqual(
            self.profit(**{"from": today().isoformat(), "to": old.isoformat()}).json()["code"], "bad_range"
        )
        self.assertEqual(
            self.profit(**{"from": (today() - timedelta(days=400)).isoformat()}).json()["code"],
            "range_too_long",
        )
        self.assertEqual(self.profit(user=self.manager).status_code, 403)
        self.assertEqual(self.profit(user=self.cashier).status_code, 403)
        self.assertEqual(
            self.client_for(self.owner, self.bazar).get(f"{R}profit/").json()["total"]["sales"], "0.00"
        )
        other = (
            self.client_for(self.other_owner, self.other_branch).get(f"{R}profit/", {"branch": "all"}).json()
        )
        self.assertEqual(other["total"]["sales"], "0.00")

    def test_dashboard_profit_for_owner_only(self):
        self.assertEqual(self.dash().json()["profit"]["gross_profit"], "1200.00")
        self.assertIsNone(self.dash(user=self.manager).json()["profit"])


class VoidedAndAdjustmentsTests(DashboardTestCase):
    def test_voided_report(self):
        bill = self.sell(user=self.manager, payments=[{"method": "cash", "amount": "3000"}]).json()
        self.client_for(self.manager).post(f"{SALES}{bill['id']}/void/", {"reason": "Customer refused"})
        r = self.client_for(self.owner).get(f"{R}voided/")
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        self.assertEqual(body["total"], {"count": 1, "amount": "3000.00"})
        row = body["bills"][0]
        self.assertEqual(
            (row["number"], row["void_reason"], row["minutes_after"]), (bill["number"], "Customer refused", 0)
        )
        self.assertEqual(body["by_user"][0]["count"], 1)
        self.assertEqual(self.client_for(self.manager).get(f"{R}voided/").status_code, 403)

    def test_adjustments_report(self):
        adjust_stock(
            user=self.manager,
            branch=self.main,
            variant=self.shirt,
            reason="damaged",
            quantity_change="-1",
            note="Torn",
        )
        adjust_stock(
            user=self.manager,
            branch=self.main,
            variant=self.lawn,
            reason="cut_piece_waste",
            quantity_change="-0.5",
        )
        r = self.client_for(self.owner).get(f"{R}adjustments/")
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        self.assertEqual(body["total"], {"count": 2, "value": "-900.00", "missing_cost": 1})
        rows = {row["reason"]: row for row in body["rows"]}
        self.assertEqual((rows["damaged"]["value"], rows["damaged"]["note"]), ("-900.00", "Torn"))
        self.assertIsNone(rows["cut_piece_waste"]["value"])
        self.assertEqual(
            self.client_for(self.owner)
            .get(f"{R}adjustments/", {"reason": "damaged"})
            .json()["total"]["count"],
            1,
        )
        other = self.client_for(self.other_owner, self.other_branch).get(f"{R}adjustments/").json()
        self.assertEqual(other["rows"], [])
