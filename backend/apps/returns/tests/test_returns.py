"""Returns, exchanges and store credit vouchers (docs/BUSINESS_RULES.md §9)."""

import uuid
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.customers.models import Customer
from apps.inventory.models import StockMovement
from apps.returns.models import StoreCreditVoucher
from apps.sales.models import Sale
from apps.sales.tests.base import SALES, BillingTestCase

RETURNS = "/api/v1/returns/"


def day(n=3):
    return (timezone.localdate() + timedelta(days=n)).isoformat()


class ReturnTestCase(BillingTestCase):
    def bill(self, **kwargs):
        r = self.sell(**kwargs)
        self.assertEqual(r.status_code, 201, r.json())
        return r.json()

    def item(self, bill, index=0):
        return bill["items"][index]["id"]

    def ret(self, bill, items, user=None, **extra):
        payload = {"sale": bill["id"], "items": items, **extra}
        return self.client_for(user).post(RETURNS, payload, format="json")


class ReturnTests(ReturnTestCase):
    def test_partial_return_cash_back_to_stock(self):
        bill = self.bill()  # 2 shirts × 1500
        r = self.ret(
            bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash", reason="Size"
        )
        body = r.json()
        self.assertEqual(r.status_code, 201, body)
        self.assertEqual(body["number"], "R-MAIN-000001")
        self.assertEqual(body["refund_total"], "1500.00")
        self.assertEqual(body["payout"], "1500.00")
        self.assertEqual(self.stock(self.shirt), Decimal("9"))
        self.assertTrue(
            StockMovement.objects.filter(movement_type="return", reference="R-MAIN-000001").exists()
        )
        sale = Sale.objects.get(pk=bill["id"])
        self.assertEqual(sale.returned_total, Decimal("1500.00"))
        self.assertEqual(sale.items.get().returned_quantity, Decimal("1"))

    def test_damaged_does_not_restock(self):
        bill = self.bill()
        self.ret(
            bill,
            [{"sale_item": self.item(bill), "quantity": "1", "condition": "damaged"}],
            refund_method="cash",
        )
        self.assertEqual(self.stock(self.shirt), Decimal("8"))

    def test_refund_is_what_was_paid_after_discount(self):
        # 3 shirts = 4500, bill discount 450 (manager) → 4050; one shirt refunds 1350
        bill = self.bill(
            user=self.manager,
            items=[{"variant": self.shirt.id, "quantity": "3"}],
            bill_discount="450",
            payments=[{"method": "cash", "amount": "4050"}],
        )
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
        self.assertEqual(r.json()["refund_total"], "1350.00")

    def test_last_units_get_exact_remainder(self):
        # 1 m lawn = 400; bill discount 100 over 3 m (1200) → line 1100. Return 1 + 1 + 1 = 1100 exactly.
        bill = self.bill(
            user=self.manager,
            items=[{"variant": self.lawn.id, "quantity": "3"}],
            bill_discount="100",
            payments=[{"method": "cash", "amount": "1100"}],
        )
        refunds = []
        for _ in range(3):
            r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
            refunds.append(Decimal(r.json()["refund_total"]))
        self.assertEqual(refunds, [Decimal("366.67"), Decimal("366.67"), Decimal("366.66")])
        self.assertEqual(sum(refunds), Decimal("1100.00"))

    def test_cannot_return_more_than_left(self):
        bill = self.bill()
        self.ret(bill, [{"sale_item": self.item(bill), "quantity": "2"}], refund_method="cash")
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
        self.assertEqual(r.json()["code"], "too_much_returned")

    def test_rules(self):
        bill = self.bill()
        item = self.item(bill)
        self.assertEqual(self.ret(bill, []).status_code, 400)
        self.assertEqual(
            self.ret(bill, [{"sale_item": item, "quantity": "1.5"}], refund_method="cash").json()["code"],
            "quantity_must_be_whole",
        )
        self.assertEqual(
            self.ret(bill, [{"sale_item": item, "quantity": "1"}]).json()["code"], "refund_method_required"
        )
        r = self.ret(bill, [{"sale_item": item, "quantity": "1"}], refund_method="account")
        self.assertEqual(r.json()["code"], "account_required")
        ok = self.ret(
            bill, [{"sale_item": item, "quantity": "1"}], refund_method="account", refund_account=self.jazz.id
        )
        self.assertEqual(ok.json()["refund_account_name"], "JazzCash 0300")

    def test_late_return_needs_manager(self):
        bill = self.bill()
        Sale.objects.filter(pk=bill["id"]).update(created_at=timezone.now() - timedelta(days=20))
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
        self.assertEqual(r.json()["code"], "return_too_late")
        ok = self.ret(
            bill, [{"sale_item": self.item(bill), "quantity": "1"}], user=self.manager, refund_method="cash"
        )
        self.assertTrue(ok.json()["late_approved"])

    def test_voided_bill_cannot_be_returned(self):
        bill = self.bill()
        self.client_for(self.manager).post(f"{SALES}{bill['id']}/void/", {"reason": "x"}, format="json")
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
        self.assertEqual(r.json()["code"], "return_voided")

    def test_bill_with_return_cannot_be_voided(self):
        bill = self.bill()
        self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
        r = self.client_for(self.manager).post(f"{SALES}{bill['id']}/void/", {"reason": "x"}, format="json")
        self.assertEqual(r.json()["code"], "void_has_returns")

    def test_preview(self):
        bill = self.bill()
        r = self.client_for().post(
            RETURNS + "preview/",
            {"sale": bill["id"], "items": [{"sale_item": self.item(bill), "quantity": "2"}]},
            format="json",
        )
        self.assertEqual(r.json()["refund_total"], "3000.00")
        self.assertEqual(r.json()["available"], "3000.00")

    def test_other_store_cannot_return(self):
        bill = self.bill()
        r = self.client_for(self.other_owner, self.other_branch).post(
            RETURNS,
            {"sale": bill["id"], "items": [{"sale_item": self.item(bill), "quantity": "1"}]},
            format="json",
        )
        self.assertEqual(r.json()["code"], "not_found")


class UdhaarReturnTests(ReturnTestCase):
    def test_refund_reduces_udhaar_first(self):
        customer = Customer.objects.create(store=self.store, name="Asif", phone="03001234567")
        # 2 shirts 3000, paid 1000 → udhaar 2000. Return 1 shirt (1500) → all goes to udhaar.
        bill = self.bill(
            payments=[{"method": "cash", "amount": "1000"}], customer=customer.id, due_date=day()
        )
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}])
        body = r.json()
        self.assertEqual(r.status_code, 201, body)
        self.assertEqual((body["udhaar_reduced"], body["payout"]), ("1500.00", "0.00"))
        sale = Sale.objects.get(pk=bill["id"])
        self.assertEqual((sale.balance_due, sale.payment_status), (Decimal("500.00"), "partial"))
        customer.refresh_from_db()
        self.assertEqual(customer.balance, Decimal("500.00"))
        self.assertEqual(customer.ledger.order_by("-id").first().entry_type, "return_credit")
        # Second shirt: 500 clears udhaar, 1000 paid out
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="cash")
        self.assertEqual((r.json()["udhaar_reduced"], r.json()["payout"]), ("500.00", "1000.00"))
        self.assertEqual(Sale.objects.get(pk=bill["id"]).payment_status, "paid")


class VoucherTests(ReturnTestCase):
    def test_voucher_refund_and_use_at_till(self):
        bill = self.bill()
        r = self.ret(bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="voucher")
        code = r.json()["voucher"]["code"]
        self.assertEqual(r.json()["voucher"]["balance"], "1500.00")
        self.assertEqual(
            self.client_for().get(f"{RETURNS}vouchers/{code.lower()}/").json()["balance"], "1500.00"
        )
        # Use 400 of it on a meter of lawn
        sale = self.sell(
            items=[{"variant": self.lawn.id, "quantity": "1"}],
            payments=[{"method": "voucher", "voucher_code": code, "amount": "400"}],
        )
        self.assertEqual(sale.status_code, 201, sale.json())
        self.assertEqual(StoreCreditVoucher.objects.get(code=code).balance, Decimal("1100.00"))
        # Voiding gives the voucher money back
        self.client_for(self.manager).post(
            f"{SALES}{sale.json()['id']}/void/", {"reason": "x"}, format="json"
        )
        self.assertEqual(StoreCreditVoucher.objects.get(code=code).balance, Decimal("1500.00"))

    def test_voucher_limits(self):
        bill = self.bill()
        code = self.ret(
            bill, [{"sale_item": self.item(bill), "quantity": "1"}], refund_method="voucher"
        ).json()["voucher"]["code"]
        too_much = self.sell(payments=[{"method": "voucher", "voucher_code": code, "amount": "3000"}])
        self.assertEqual(too_much.json()["code"], "voucher_balance")
        no_cash = self.sell(
            items=[{"variant": self.lawn.id, "quantity": "1"}],
            payments=[{"method": "voucher", "voucher_code": code, "amount": "1000"}],
            change_confirmed=True,
        )
        self.assertEqual(no_cash.json()["code"], "voucher_no_change")
        missing = self.sell(payments=[{"method": "voucher", "voucher_code": "VNOPE", "amount": "100"}])
        self.assertEqual(missing.json()["code"], "voucher_not_found")


class ExchangeTests(ReturnTestCase):
    def exchange(self, bill, items, new_items, payments=None, **extra):
        payload = {
            "sale": bill["id"],
            "items": items,
            "new_sale": {"uuid": str(uuid.uuid4()), "items": new_items, "payments": payments or []},
            **extra,
        }
        return self.client_for().post(RETURNS + "exchange/", payload, format="json")

    def test_exchange_for_dearer_item_customer_pays_difference(self):
        bill = self.bill(
            items=[{"variant": self.lawn.id, "quantity": "2"}], payments=[{"method": "cash", "amount": "800"}]
        )
        r = self.exchange(
            bill,
            [{"sale_item": self.item(bill), "quantity": "2"}],
            [{"variant": self.shirt.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "700"}],
        )
        body = r.json()
        self.assertEqual(r.status_code, 201, body)
        self.assertEqual((body["return"]["exchange_credit"], body["return"]["payout"]), ("800.00", "0.00"))
        new = body["sale"]
        self.assertEqual(new["total"], "1500.00")
        self.assertEqual(
            [(p["method"], p["amount"]) for p in new["payments"]],
            [("exchange", "800.00"), ("cash", "700.00")],
        )
        self.assertEqual(new["payment_status"], "paid")
        self.assertEqual(body["return"]["exchange_sale_number"], new["number"])
        self.assertEqual(self.stock(self.lawn), Decimal("50"))
        self.assertEqual(self.stock(self.shirt), Decimal("9"))
        # The exchange bill cannot be voided
        v = self.client_for(self.manager).post(f"{SALES}{new['id']}/void/", {"reason": "x"}, format="json")
        self.assertEqual(v.json()["code"], "void_has_exchange")

    def test_exchange_for_cheaper_item_refunds_rest(self):
        bill = self.bill()  # 2 shirts 3000
        r = self.exchange(
            bill,
            [{"sale_item": self.item(bill), "quantity": "1"}],
            [{"variant": self.lawn.id, "quantity": "2"}],
            refund_method="cash",
        )
        body = r.json()
        self.assertEqual(r.status_code, 201, body)
        self.assertEqual((body["return"]["exchange_credit"], body["return"]["payout"]), ("800.00", "700.00"))
        self.assertEqual(body["sale"]["total"], "800.00")

    def test_exchange_needs_refund_method_for_leftover(self):
        bill = self.bill()
        r = self.exchange(
            bill,
            [{"sale_item": self.item(bill), "quantity": "1"}],
            [{"variant": self.lawn.id, "quantity": "1"}],
        )
        self.assertEqual(r.json()["code"], "refund_method_required")
        self.assertFalse(Sale.objects.filter(number="S-MAIN-000002").exists())
        self.assertEqual(self.stock(self.shirt), Decimal("8"))
