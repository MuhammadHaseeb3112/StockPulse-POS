"""Customers, khata, later payments (vasooli) with allocation, due list."""

from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.customers.models import Customer
from apps.customers.services import normalize_phone
from apps.sales.models import Sale
from apps.sales.tests.base import CUSTOMERS, SALES, BillingTestCase


def day(n=1):
    return (timezone.localdate() + timedelta(days=n)).isoformat()


class CustomerTests(BillingTestCase):
    def test_phone_formats(self):
        for raw in ["0300-1234567", "+92 300 1234567", "923001234567", "3001234567", "0092 300 1234567"]:
            self.assertEqual(normalize_phone(raw), "03001234567")

    def test_create_search_and_duplicate(self):
        client = self.client_for()
        r = client.post(CUSTOMERS, {"name": " Asif  Ali ", "phone": "0300 1234567"}, format="json")
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(r.json()["name"], "Asif Ali")
        dup = client.post(CUSTOMERS, {"name": "X", "phone": "+923001234567"}, format="json")
        self.assertEqual(dup.json()["code"], "phone_taken")
        self.assertEqual(client.get(CUSTOMERS, {"search": "asif"}).json()["count"], 1)
        self.assertEqual(client.get(CUSTOMERS, {"search": "1234567"}).json()["count"], 1)

    def test_cashier_cannot_edit_or_set_limit(self):
        client = self.client_for()
        created = client.post(
            CUSTOMERS, {"name": "Asif", "phone": "03001234567", "credit_limit": "500"}, format="json"
        )
        self.assertIsNone(created.json()["credit_limit"])
        r = client.patch(f"{CUSTOMERS}{created.json()['id']}/", {"credit_limit": "500"}, format="json")
        self.assertEqual(r.status_code, 403)
        ok = self.client_for(self.manager).patch(
            f"{CUSTOMERS}{created.json()['id']}/", {"credit_limit": "500"}, format="json"
        )
        self.assertEqual(ok.json()["credit_limit"], "500.00")

    def test_other_store_customer_hidden(self):
        customer = Customer.objects.create(store=self.store, name="Asif", phone="03001234567")
        r = self.client_for(self.other_owner, self.other_branch).get(f"{CUSTOMERS}{customer.id}/")
        self.assertEqual(r.status_code, 404)


class VasooliTests(BillingTestCase):
    def setUp(self):
        self.customer = Customer.objects.create(store=self.store, name="Asif", phone="03001234567")
        self.bill1 = self.sell(payments=[], customer=self.customer.id, due_date=day(1)).json()
        self.bill2 = self.sell(
            items=[{"variant": self.lawn.id, "quantity": "5"}],
            payments=[{"method": "cash", "amount": "500"}],
            customer=self.customer.id,
            due_date=day(5),
        ).json()
        self.url = f"{CUSTOMERS}{self.customer.id}/payments/"

    def test_payment_goes_to_oldest_bill_first(self):
        r = self.client_for().post(self.url, {"amount": "3500", "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 201, r.json())
        body = r.json()
        self.assertEqual(body["number"], "P-MAIN-000001")
        self.assertEqual(
            [(a["sale_number"], a["amount"]) for a in body["allocations"]],
            [("S-MAIN-000001", "3000.00"), ("S-MAIN-000002", "500.00")],
        )
        b1, b2 = Sale.objects.get(pk=self.bill1["id"]), Sale.objects.get(pk=self.bill2["id"])
        self.assertEqual((b1.payment_status, b1.balance_due), ("paid", Decimal("0.00")))
        self.assertEqual((b2.payment_status, b2.balance_due), ("partial", Decimal("1000.00")))
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.balance, Decimal("1000.00"))

    def test_payment_to_chosen_bill(self):
        r = self.client_for().post(
            self.url,
            {
                "amount": "1500",
                "method": "jazzcash",
                "account": self.jazz.id,
                "reference": "TX9",
                "sale": self.bill2["id"],
            },
            format="json",
        )
        self.assertEqual(
            r.json()["allocations"],
            [{"sale": self.bill2["id"], "sale_number": "S-MAIN-000002", "amount": "1500.00"}],
        )
        self.assertEqual(Sale.objects.get(pk=self.bill1["id"]).payment_status, "unpaid")

    def test_cannot_pay_more_than_due(self):
        r = self.client_for().post(self.url, {"amount": "4501", "method": "cash"}, format="json")
        self.assertEqual(r.json()["code"], "more_than_due")
        r = self.client_for().post(
            self.url, {"amount": "1501", "method": "cash", "sale": self.bill2["id"]}, format="json"
        )
        self.assertEqual(r.json()["code"], "more_than_due")

    def test_khata_and_bills(self):
        self.client_for().post(self.url, {"amount": "1000", "method": "cash"}, format="json")
        ledger = self.client_for().get(f"{CUSTOMERS}{self.customer.id}/ledger/").json()["results"]
        self.assertEqual([e["entry_type"] for e in ledger], ["payment", "sale_credit", "sale_credit"])
        self.assertEqual(ledger[0]["balance_after"], "3500.00")
        bills = self.client_for().get(f"{CUSTOMERS}{self.customer.id}/bills/", {"open": "1"}).json()
        self.assertEqual(bills["count"], 2)
        detail = self.client_for().get(f"{SALES}{self.bill1['id']}/").json()
        self.assertEqual(detail["later_payments"][0]["amount"], "1000.00")

    def test_bill_with_payment_cannot_be_voided(self):
        self.client_for().post(self.url, {"amount": "100", "method": "cash"}, format="json")
        r = self.client_for(self.manager).post(
            f"{SALES}{self.bill1['id']}/void/", {"reason": "x"}, format="json"
        )
        self.assertEqual(r.json()["code"], "void_has_payments")

    def test_slip_upload(self):
        slip = SimpleUploadedFile("slip.png", b"\x89PNG fake", content_type="image/png")
        r = self.client_for().post(
            self.url,
            {"amount": "100", "method": "bank", "account": self.bank.id, "slip": slip},
            format="multipart",
        )
        self.assertEqual(r.status_code, 201, r.json())
        self.assertIn("slips/", r.json()["slip"])

    def test_due_list(self):
        client = self.client_for()
        self.assertEqual(client.get(CUSTOMERS + "due/").json()["count"], 0)
        self.assertEqual(client.get(CUSTOMERS + "due/", {"days": "1"}).json()["count"], 1)
        Sale.objects.filter(pk=self.bill2["id"]).update(due_date=timezone.localdate() - timedelta(days=3))
        self.assertEqual(client.get(CUSTOMERS + "due/").json()["results"][0]["number"], "S-MAIN-000002")
