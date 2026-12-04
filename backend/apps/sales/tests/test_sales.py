"""Billing: totals, discounts, tax, payments, change, udhaar, idempotency, void, held bills, tenancy."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.customers.models import Customer
from apps.inventory.models import StockMovement
from apps.sales.models import Sale

from .base import SALES, BillingTestCase


def tomorrow():
    return (timezone.localdate() + timedelta(days=1)).isoformat()


class CashSaleTests(BillingTestCase):
    def test_cash_sale_makes_bill_and_takes_stock(self):
        r = self.sell()
        self.assertEqual(r.status_code, 201, r.json())
        bill = r.json()
        self.assertEqual(bill["number"], "S-MAIN-000001")
        self.assertEqual(bill["total"], "3000.00")
        self.assertEqual(bill["payment_status"], "paid")
        self.assertEqual(bill["balance_due"], "0.00")
        self.assertEqual(self.stock(self.shirt), Decimal("8"))
        move = StockMovement.objects.get(movement_type="sale")
        self.assertEqual(move.reference, "S-MAIN-000001")
        self.assertEqual(move.unit_cost, Decimal("900.00"))
        item = bill["items"][0]
        self.assertEqual((item["product_name"], item["size"], item["color"]), ("Shirt", "M", "White"))
        self.assertNotIn("unit_cost", item)

    def test_numbers_follow_per_branch(self):
        self.sell()
        self.assertEqual(self.sell().json()["number"], "S-MAIN-000002")
        owner_bazar = self.sell(
            user=self.owner, branch=self.bazar, items=[{"variant": self.lawn.id, "quantity": "0"}]
        )
        self.assertEqual(owner_bazar.status_code, 400)

    def test_meter_sale_with_decimal_quantity(self):
        r = self.sell(
            items=[{"variant": self.lawn.id, "quantity": "2.5"}],
            payments=[{"method": "cash", "amount": "1000"}],
        )
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(r.json()["total"], "1000.00")
        self.assertEqual(self.stock(self.lawn), Decimal("47.5"))

    def test_piece_needs_whole_numbers(self):
        r = self.sell(items=[{"variant": self.shirt.id, "quantity": "1.5"}])
        self.assertEqual(r.json()["code"], "quantity_must_be_whole")

    def test_not_enough_stock(self):
        r = self.sell(
            items=[{"variant": self.shirt.id, "quantity": "11"}],
            payments=[{"method": "cash", "amount": "16500"}],
        )
        self.assertEqual(r.json()["code"], "insufficient_stock")
        self.assertFalse(Sale.objects.exists())

    def test_same_uuid_twice_returns_first_bill(self):
        payload = self.sale_payload()
        client = self.client_for()
        first = client.post(SALES, payload, format="json")
        second = client.post(SALES, payload, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(self.stock(self.shirt), Decimal("8"))

    def test_turned_off_item_cannot_be_sold(self):
        self.shirt.is_active = False
        self.shirt.save()
        self.assertEqual(self.sell().json()["code"], "inactive_item")

    def test_other_store_item(self):
        r = self.sell(user=self.other_owner, branch=self.other_branch)
        self.assertEqual(r.json()["code"], "variant_not_found")


class DiscountAndTaxTests(BillingTestCase):
    def test_line_and_bill_discount(self):
        r = self.sell(
            items=[
                {"variant": self.shirt.id, "quantity": "1", "manual_discount": "100"},
                {"variant": self.lawn.id, "quantity": "2"},
            ],
            bill_discount="100",
            payments=[{"method": "cash", "amount": "2100"}],
        )
        bill = r.json()
        self.assertEqual(r.status_code, 201, bill)
        self.assertEqual(bill["subtotal"], "2300.00")
        self.assertEqual(bill["manual_discount"], "200.00")
        self.assertEqual(bill["total"], "2100.00")
        shares = [Decimal(i["manual_discount"]) for i in bill["items"]]
        self.assertEqual(sum(shares), Decimal("200"))
        self.assertEqual(sum(Decimal(i["line_total"]) for i in bill["items"]), Decimal("2100"))

    def test_cashier_discount_limit(self):
        r = self.sell(bill_discount="400", payments=[{"method": "cash", "amount": "2600"}])
        self.assertEqual(r.json()["code"], "discount_limit")
        ok = self.sell(
            user=self.manager, bill_discount="400", payments=[{"method": "cash", "amount": "2600"}]
        )
        self.assertEqual(ok.status_code, 201)

    def test_discount_more_than_price(self):
        r = self.sell(
            user=self.owner, items=[{"variant": self.shirt.id, "quantity": "1", "manual_discount": "1600"}]
        )
        self.assertEqual(r.json()["code"], "bad_discount")

    def test_tax_included(self):
        self.store.tax_rate = Decimal("18")
        self.store.prices_include_tax = True
        self.store.save()
        bill = self.sell(
            items=[{"variant": self.shirt.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "1500"}],
        ).json()
        self.assertEqual(bill["total"], "1500.00")
        self.assertEqual(bill["tax_total"], "228.81")

    def test_tax_added(self):
        self.store.tax_rate = Decimal("5")
        self.store.prices_include_tax = False
        self.store.save()
        bill = self.sell(
            items=[{"variant": self.shirt.id, "quantity": "1"}],
            payments=[{"method": "cash", "amount": "1575"}],
        ).json()
        self.assertEqual(bill["total"], "1575.00")
        self.assertEqual(bill["tax_total"], "75.00")

    def test_quote_matches_sale(self):
        client = self.client_for()
        quote = client.post(
            SALES + "quote/",
            {"items": [{"variant": self.lawn.id, "quantity": "1.25"}], "bill_discount": "50"},
            format="json",
        ).json()
        self.assertEqual(quote["total"], "450.00")
        self.assertEqual(quote["lines"][0]["gross"], "500.00")


class PaymentTests(BillingTestCase):
    def test_split_payment_with_accounts(self):
        r = self.sell(
            payments=[
                {"method": "cash", "amount": "1000"},
                {"method": "jazzcash", "account": self.jazz.id, "amount": "2000", "reference": "TX1"},
            ]
        )
        bill = r.json()
        self.assertEqual(r.status_code, 201, bill)
        self.assertEqual([p["method"] for p in bill["payments"]], ["cash", "jazzcash"])
        self.assertEqual(bill["payments"][1]["account_name"], "JazzCash 0300")

    def test_non_cash_needs_matching_account(self):
        self.assertEqual(
            self.sell(payments=[{"method": "jazzcash", "amount": "3000"}]).json()["code"], "account_required"
        )
        wrong = self.sell(payments=[{"method": "jazzcash", "account": self.bank.id, "amount": "3000"}])
        self.assertEqual(wrong.json()["code"], "bad_account")

    def test_overpayment_gives_cash_change_after_confirm(self):
        payments = [{"method": "jazzcash", "account": self.jazz.id, "amount": "3300"}]
        r = self.sell(payments=payments)
        self.assertEqual(r.json()["code"], "change_not_confirmed")
        self.assertEqual(r.json()["fields"]["change"], ["300.00"])
        bill = self.sell(payments=payments, change_confirmed=True).json()
        self.assertEqual(bill["change_given"], "300.00")
        self.assertEqual(bill["received_total"], "3300.00")
        self.assertEqual(bill["paid_total"], "3000.00")


class UdhaarTests(BillingTestCase):
    def test_partial_udhaar_creates_customer_and_khata(self):
        r = self.sell(
            payments=[{"method": "cash", "amount": "1000"}],
            customer_name="Asif",
            customer_phone="+92 300 1234567",
            due_date=tomorrow(),
        )
        bill = r.json()
        self.assertEqual(r.status_code, 201, bill)
        self.assertEqual(bill["payment_status"], "partial")
        self.assertEqual(bill["balance_due"], "2000.00")
        customer = Customer.objects.get(phone="03001234567")
        self.assertEqual(customer.balance, Decimal("2000.00"))
        self.assertEqual(customer.total_spent, Decimal("3000.00"))
        self.assertEqual(customer.ledger.get().entry_type, "sale_credit")

    def test_full_udhaar_with_no_payment(self):
        bill = self.sell(
            payments=[], customer_name="Asif", customer_phone="03001234567", due_date=tomorrow()
        ).json()
        self.assertEqual(bill["payment_status"], "unpaid")

    def test_udhaar_needs_customer_and_due_date(self):
        self.assertEqual(self.sell(payments=[]).json()["code"], "customer_required")
        r = self.sell(payments=[], customer_name="Asif", customer_phone="03001234567")
        self.assertEqual(r.json()["code"], "due_date_required")
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        r = self.sell(payments=[], customer_name="Asif", customer_phone="03001234567", due_date=past)
        self.assertEqual(r.json()["code"], "bad_due_date")

    def test_bad_phone(self):
        r = self.sell(payments=[], customer_name="Asif", customer_phone="12345", due_date=tomorrow())
        self.assertEqual(r.json()["code"], "bad_phone")

    def test_cashier_credit_setting(self):
        self.store.cashiers_can_give_credit = False
        self.store.save()
        r = self.sell(payments=[], customer_name="Asif", customer_phone="03001234567", due_date=tomorrow())
        self.assertEqual(r.json()["code"], "credit_not_allowed")
        ok = self.sell(
            user=self.manager,
            payments=[],
            customer_name="Asif",
            customer_phone="03001234567",
            due_date=tomorrow(),
        )
        self.assertEqual(ok.status_code, 201)

    def test_credit_limit(self):
        customer = Customer.objects.create(
            store=self.store, name="Asif", phone="03001234567", credit_limit=Decimal("2500")
        )
        r = self.sell(payments=[], customer=customer.id, due_date=tomorrow())
        self.assertEqual(r.json()["code"], "credit_limit")
        ok = self.sell(user=self.manager, payments=[], customer=customer.id, due_date=tomorrow())
        self.assertEqual(ok.status_code, 201)

    def test_paid_bill_ignores_due_date(self):
        bill = self.sell(due_date=tomorrow()).json()
        self.assertIsNone(bill["due_date"])


class VoidTests(BillingTestCase):
    def test_manager_voids_today_bill_and_stock_returns(self):
        bill = self.sell(
            payments=[], customer_name="Asif", customer_phone="03001234567", due_date=tomorrow()
        ).json()
        r = self.client_for(self.manager).post(
            f"{SALES}{bill['id']}/void/", {"reason": "Wrong size"}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["status"], "voided")
        self.assertEqual(self.stock(self.shirt), Decimal("10"))
        customer = Customer.objects.get()
        self.assertEqual(customer.balance, Decimal("0.00"))
        self.assertEqual(customer.total_spent, Decimal("0.00"))
        again = self.client_for(self.manager).post(
            f"{SALES}{bill['id']}/void/", {"reason": "x"}, format="json"
        )
        self.assertEqual(again.json()["code"], "already_voided")

    def test_cashier_cannot_void(self):
        bill = self.sell().json()
        r = self.client_for().post(f"{SALES}{bill['id']}/void/", {"reason": "x"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_old_bill_cannot_be_voided(self):
        bill = self.sell().json()
        Sale.objects.filter(pk=bill["id"]).update(created_at=timezone.now() - timedelta(days=2))
        r = self.client_for(self.manager).post(f"{SALES}{bill['id']}/void/", {"reason": "x"}, format="json")
        self.assertEqual(r.json()["code"], "void_too_late")

    def test_void_needs_reason(self):
        bill = self.sell().json()
        r = self.client_for(self.manager).post(f"{SALES}{bill['id']}/void/", {"reason": "  "}, format="json")
        self.assertEqual(r.status_code, 400)


class ListAndHeldTests(BillingTestCase):
    def test_list_by_number_and_branch(self):
        bill = self.sell().json()
        client = self.client_for()
        rows = client.get(SALES).json()["results"]
        self.assertEqual([r["number"] for r in rows], [bill["number"]])
        self.assertEqual(client.get(SALES + "by-number/s-main-000001/").json()["id"], bill["id"])
        self.assertEqual(client.get(SALES, {"q": "000001"}).json()["count"], 1)
        bazar = self.client_for(self.owner, self.bazar).get(SALES).json()
        self.assertEqual(bazar["count"], 0)

    def test_other_store_cannot_read_bill(self):
        bill = self.sell().json()
        r = self.client_for(self.other_owner, self.other_branch).get(f"{SALES}{bill['id']}/")
        self.assertEqual(r.status_code, 404)

    def test_hold_and_resume(self):
        client = self.client_for()
        r = client.post(
            SALES + "held/",
            {"label": "Red shirt lady", "cart": {"items": [{"variant": self.shirt.id}]}},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.json())
        held = client.get(SALES + "held/").json()
        self.assertEqual(held[0]["label"], "Red shirt lady")
        self.assertEqual(client.delete(f"{SALES}held/{held[0]['id']}/").status_code, 204)
        self.assertEqual(self.client_for(self.owner, self.bazar).get(SALES + "held/").json(), [])
