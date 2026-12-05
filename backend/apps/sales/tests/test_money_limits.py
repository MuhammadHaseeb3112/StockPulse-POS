"""Money sanity limits: plain numbers only, largest payment, overpay limit (hardening, Dec 2026)."""

from decimal import Decimal

from django.test import override_settings

from apps.customers.models import Customer
from apps.inventory.tests.test_inventory import InventoryTestCase
from apps.promotions.tests.test_promotions import PROMOS, PromoTestCase, ago, later
from apps.returns.tests.test_returns import RETURNS
from apps.sales.models import Sale

from .base import CUSTOMERS, BillingTestCase

BAD_NUMBERS = ["1e9", "1E3", "NaN", "nan", "Infinity", "-Infinity", "1,000", "12abc", "", "0x10"]


class PlainNumberTests(BillingTestCase):
    def test_bad_payment_amounts_are_refused(self):
        for bad in BAD_NUMBERS:
            r = self.sell(payments=[{"method": "cash", "amount": bad}])
            self.assertEqual(r.status_code, 400, bad)
            self.assertEqual(r.json()["code"], "bad_amount", bad)
            self.assertIn("amount", r.json()["fields"])
        self.assertFalse(Sale.objects.exists())

    def test_bad_discounts_and_quantities_are_refused(self):
        r = self.sell(bill_discount="1e2")
        self.assertEqual(r.json()["code"], "bad_amount")
        r = self.sell(items=[{"variant": self.shirt.id, "quantity": "2e0"}])
        self.assertEqual(r.json()["code"], "bad_quantity")
        self.assertIn("quantity", r.json()["fields"])
        r = self.sell(items=[{"variant": self.shirt.id, "quantity": "2", "manual_discount": "Infinity"}])
        self.assertEqual(r.json()["code"], "bad_amount")

    def test_plain_numbers_still_work(self):
        for good in ["3000", "3000.00", "3000.5", " 3000 "]:
            r = self.sell(payments=[{"method": "cash", "amount": good}], change_confirmed=True)
            self.assertEqual(r.status_code, 201, (good, r.json()))

    def test_json_numbers_still_work(self):
        r = self.sell(payments=[{"method": "cash", "amount": 3000}])
        self.assertEqual(r.status_code, 201, r.json())


class PaymentLimitTests(BillingTestCase):
    def test_one_payment_line_above_the_max_is_refused(self):
        r = self.sell(payments=[{"method": "cash", "amount": "10000000.01"}], change_confirmed=True)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "amount_too_large")
        self.assertFalse(Sale.objects.exists())

    @override_settings(MAX_PAYMENT_AMOUNT=5000)
    def test_max_comes_from_settings(self):
        r = self.sell(payments=[{"method": "cash", "amount": "5000.01"}], change_confirmed=True)
        self.assertEqual(r.json()["code"], "amount_too_large")
        r = self.sell(payments=[{"method": "cash", "amount": "5000"}], change_confirmed=True)
        self.assertEqual(r.status_code, 201, r.json())

    def test_small_bill_can_take_total_plus_100000(self):
        # Bill 3,000: 10x = 30,000, but up to 3,000 + 100,000 is always allowed.
        r = self.sell(payments=[{"method": "cash", "amount": "103000"}], change_confirmed=True)
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(r.json()["change_given"], "100000.00")
        r = self.sell(payments=[{"method": "cash", "amount": "103000.01"}], change_confirmed=True)
        self.assertEqual(r.json()["code"], "amount_too_large")

    def test_big_bill_can_take_up_to_10_times_its_total(self):
        lawn_40m = [{"variant": self.lawn.id, "quantity": "40"}]  # 40 x 400 = 16,000
        r = self.sell(
            items=lawn_40m, payments=[{"method": "cash", "amount": "160000.01"}], change_confirmed=True
        )
        self.assertEqual(r.json()["code"], "amount_too_large")
        r = self.sell(
            items=lawn_40m, payments=[{"method": "cash", "amount": "160000"}], change_confirmed=True
        )
        self.assertEqual(r.status_code, 201, r.json())

    def test_split_payment_counts_the_total_received(self):
        r = self.sell(
            payments=[
                {"method": "cash", "amount": "60000"},
                {"method": "jazzcash", "account": self.jazz.id, "amount": "60000"},
            ],
            change_confirmed=True,
        )
        self.assertEqual(r.json()["code"], "amount_too_large")

    def test_jazzcash_overpay_still_gives_cash_change(self):
        # Business rule: bill 3,000, JazzCash 3,300 → Rs 300 back in cash.
        r = self.sell(
            payments=[{"method": "jazzcash", "account": self.jazz.id, "amount": "3300"}],
            change_confirmed=True,
        )
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(r.json()["change_given"], "300.00")

    def test_change_is_never_more_than_the_money_received(self):
        r = self.sell(payments=[{"method": "cash", "amount": "4000"}], change_confirmed=True)
        bill = Sale.objects.get(pk=r.json()["id"])
        self.assertLessEqual(bill.change_given, bill.received_total)
        self.assertEqual(bill.received_total - bill.change_given, bill.paid_total)


class VasooliLimitTests(BillingTestCase):
    def setUp(self):
        self.customer = Customer.objects.create(store=self.store, name="Asif", phone="03001234567")
        self.sell(payments=[], customer=self.customer.id, due_date="2099-01-01")
        self.url = f"{CUSTOMERS}{self.customer.id}/payments/"

    def test_bad_number_is_refused(self):
        for bad in ["1e3", "NaN", "Infinity"]:
            r = self.client_for().post(self.url, {"amount": bad, "method": "cash"}, format="json")
            self.assertEqual(r.json()["code"], "bad_amount", bad)

    @override_settings(MAX_PAYMENT_AMOUNT=1000)
    def test_max_payment_applies_to_vasooli(self):
        r = self.client_for().post(self.url, {"amount": "1000.01", "method": "cash"}, format="json")
        self.assertEqual(r.json()["code"], "amount_too_large")
        r = self.client_for().post(self.url, {"amount": "1000", "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 201, r.json())
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.balance, Decimal("2000.00"))


class ReturnNumberTests(BillingTestCase):
    def test_bad_return_quantity_is_refused(self):
        bill = self.sell().json()
        r = self.client_for().post(
            RETURNS,
            {"sale": bill["id"], "items": [{"sale_item": bill["items"][0]["id"], "quantity": "1e0"}]},
            format="json",
        )
        self.assertEqual(r.json()["code"], "bad_quantity")


class StockCostNumberTests(InventoryTestCase):
    def test_bad_cost_on_stock_receive_is_refused(self):
        r = self.client_for(self.manager).post(
            "/api/v1/inventory/stock/receive/",
            {"lines": [{"variant": self.shirt.id, "quantity": "5", "unit_cost": "9e2"}]},
            format="json",
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "bad_amount")

    def test_bad_quantity_on_stock_receive_and_adjust_says_quantity(self):
        manager = self.client_for(self.manager)
        r = manager.post(
            "/api/v1/inventory/stock/receive/",
            {"lines": [{"variant": self.shirt.id, "quantity": "1e1"}]},
            format="json",
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "bad_quantity")
        r = manager.post(
            "/api/v1/inventory/stock/adjust/",
            {"variant": self.shirt.id, "reason": "damaged", "quantity_change": "-1e1"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "bad_quantity")


class PromotionNumberTests(PromoTestCase):
    def test_bad_promotion_value_is_refused(self):
        payload = {
            "name": "Eid Sale",
            "promo_type": "percent",
            "value": "2e1",
            "starts_at": ago(hours=1).isoformat(),
            "ends_at": later(days=7).isoformat(),
            "targets": [{"category": self.shirts.id}],
        }
        r = self.client_for(self.manager).post(PROMOS, payload, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "bad_amount")


class DatabaseCheckTests(BillingTestCase):
    """CHECK constraints: the database itself refuses negative money and zero quantities."""

    def assert_refused(self, model, pk, **values):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            model.objects.filter(pk=pk).update(**values)

    def test_bill_money_cannot_be_negative(self):
        bill = self.sell().json()
        for field in ["total", "paid_total", "balance_due", "change_given", "received_total", "subtotal"]:
            self.assert_refused(Sale, bill["id"], **{field: Decimal("-1")})

    def test_bill_lines_and_payments(self):
        from apps.sales.models import Payment, SaleItem

        bill = self.sell().json()
        item_id = bill["items"][0]["id"]
        self.assert_refused(SaleItem, item_id, quantity=Decimal("0"))
        self.assert_refused(SaleItem, item_id, list_price=Decimal("-1"))
        self.assert_refused(SaleItem, item_id, line_total=Decimal("-0.01"))
        self.assert_refused(SaleItem, item_id, returned_quantity=Decimal("-1"))
        payment = Payment.objects.get(sale_id=bill["id"])
        self.assert_refused(Payment, payment.pk, amount=Decimal("0"))

    def test_vasooli_returns_and_vouchers(self):
        from apps.customers.models import CustomerPayment
        from apps.returns.models import ReturnItem, StoreCreditVoucher

        customer = Customer.objects.create(store=self.store, name="Asif", phone="03001234567")
        bill = self.sell(payments=[], customer=customer.id, due_date="2099-01-01").json()
        pay = (
            self.client_for()
            .post(f"{CUSTOMERS}{customer.id}/payments/", {"amount": "500", "method": "cash"}, format="json")
            .json()
        )
        self.assert_refused(CustomerPayment, pay["id"], amount=Decimal("0"))

        paid = self.sell().json()
        r = self.client_for().post(
            RETURNS,
            {
                "sale": paid["id"],
                "items": [{"sale_item": paid["items"][0]["id"], "quantity": "1"}],
                "refund_method": "voucher",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.json())
        item = ReturnItem.objects.get()
        self.assert_refused(ReturnItem, item.pk, quantity=Decimal("0"))
        self.assert_refused(ReturnItem, item.pk, refund_amount=Decimal("-1"))
        voucher = StoreCreditVoucher.objects.get()
        self.assert_refused(StoreCreditVoucher, voucher.pk, balance=Decimal("-1"))
        self.assert_refused(StoreCreditVoucher, voucher.pk, amount=Decimal("-1"))
        self.assertIsNotNone(bill["id"])
