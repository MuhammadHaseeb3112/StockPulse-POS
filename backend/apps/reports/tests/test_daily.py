"""Daily report: methods, accounts, expected cash, refunds, vouchers, cashiers, dates and roles."""

from datetime import timedelta

from apps.customers.services import receive_payment
from apps.reports.tests.test_dashboard import DashboardTestCase, today
from apps.sales.tests.base import SALES

DAILY = "/api/v1/reports/daily/"
RETURNS = "/api/v1/returns/"


class DailyReportTests(DashboardTestCase):
    """setUp: cash bill 3,000 (3,500 cash, 500 change) by the cashier; udhaar bill 1,000 (400 JazzCash)."""

    def daily(self, user=None, **params):
        return self.client_for(user or self.manager).get(DAILY, params)

    def methods(self, body):
        return {m["method"]: m for m in body["methods"]}

    def return_one(self, refund_method, **extra):
        item = self.cash_bill["items"][0]
        r = self.client_for().post(
            RETURNS,
            {
                "sale": self.cash_bill["id"],
                "items": [{"sale_item": item["id"], "quantity": "1", "condition": "restock"}],
                "refund_method": refund_method,
                **extra,
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.json())
        return r.json()

    def test_methods_accounts_and_cash(self):
        r = self.daily()
        self.assertEqual(r.status_code, 200, r.json())
        body = r.json()
        m = self.methods(body)
        self.assertEqual(list(m), ["cash", "jazzcash"])
        self.assertEqual(
            (m["cash"]["at_billing"], m["cash"]["change"], m["cash"]["net"]), ("3500.00", "500.00", "3000.00")
        )
        self.assertEqual(m["jazzcash"]["net"], "400.00")
        self.assertEqual(
            body["accounts"],
            [
                {
                    "account": self.jazz.id,
                    "name": "JazzCash 0300",
                    "account_type": "jazzcash",
                    "at_billing": "400.00",
                    "recovered": "0.00",
                    "refunds": "0.00",
                    "net": "400.00",
                }
            ],
        )
        self.assertEqual(body["cash"]["expected"], "3000.00")
        self.assertEqual(body["summary"]["udhaar_given"], "600.00")
        cashiers = {c["name"]: c for c in body["cashiers"]}
        self.assertEqual(sum(c["bills"] for c in body["cashiers"]), 2)
        self.assertIn("3000.00", [c["cash_in"] for c in cashiers.values()])

    def test_recovered_and_refunds(self):
        receive_payment(
            user=self.owner, branch=self.main, customer=self.customer, amount="200", method="cash"
        )
        receive_payment(
            user=self.owner,
            branch=self.main,
            customer=self.customer,
            amount="100",
            method="jazzcash",
            account=self.jazz.id,
        )
        self.return_one("cash")
        self.return_one("account", refund_account=self.jazz.id)
        body = self.daily().json()
        m = self.methods(body)
        self.assertEqual((m["cash"]["recovered"], m["cash"]["refunds"]), ("200.00", "1500.00"))
        self.assertEqual(body["cash"]["expected"], "1700.00")  # 3500 − 500 + 200 − 1500
        self.assertEqual(
            (m["jazzcash"]["recovered"], m["jazzcash"]["refunds"], m["jazzcash"]["net"]),
            ("100.00", "1500.00", "-1000.00"),
        )
        self.assertEqual(body["accounts"][0]["net"], "-1000.00")
        self.assertEqual(body["summary"]["udhaar_recovered"], "300.00")

    def test_vouchers_are_not_cash(self):
        ret = self.return_one("voucher")
        code = ret["voucher"]["code"] if isinstance(ret.get("voucher"), dict) else ret["voucher_code"]
        r = self.sell(
            items=[{"variant": self.shirt.id, "quantity": "1"}],
            payments=[{"method": "voucher", "voucher_code": code, "amount": "1500"}],
        )
        self.assertEqual(r.status_code, 201, r.json())
        body = self.daily().json()
        self.assertEqual(body["vouchers"], {"issued": "1500.00", "spent": "1500.00"})
        self.assertEqual(body["cash"]["expected"], "3000.00")
        self.assertEqual(self.methods(body)["voucher"]["at_billing"], "1500.00")

    def test_voided_bill_money_is_left_out(self):
        bill = self.sell(user=self.manager, payments=[{"method": "cash", "amount": "3000"}]).json()
        self.client_for(self.manager).post(f"{SALES}{bill['id']}/void/", {"reason": "Duplicate"})
        body = self.daily().json()
        self.assertEqual(body["cash"]["expected"], "3000.00")
        self.assertEqual(body["summary"]["voided_count"], 1)

    def test_other_day_and_bad_dates(self):
        yesterday = (today() - timedelta(days=1)).isoformat()
        body = self.daily(date=yesterday).json()
        self.assertEqual(
            (body["date"], body["cash"]["expected"], body["methods"][0]["method"]),
            (yesterday, "0.00", "cash"),
        )
        self.assertEqual(self.daily(date="05-12-2026").json()["code"], "bad_date")
        self.assertEqual(
            self.daily(date=(today() + timedelta(days=1)).isoformat()).json()["code"], "future_date"
        )

    def test_roles_and_tenancy(self):
        self.assertEqual(self.daily(user=self.cashier).status_code, 403)
        other = self.client_for(self.other_owner, self.other_branch).get(DAILY, {"branch": "all"}).json()
        self.assertEqual((other["cash"]["expected"], other["accounts"], other["cashiers"]), ("0.00", [], []))
