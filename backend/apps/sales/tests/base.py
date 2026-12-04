"""Shared setup for billing tests: a store with two branches, staff, a shirt (pieces) and lawn (meters)."""

import uuid
from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import Unit
from apps.catalog.services import create_product_with_variants
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user
from apps.inventory.services import stock_of
from apps.tenants.models import PaymentAccount

SALES = "/api/v1/sales/"
CUSTOMERS = "/api/v1/customers/"


class BillingTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store("Kapra Ghar", cashier_max_discount_percent=Decimal("10"))
        cls.main = make_branch(cls.store, "MAIN")
        cls.bazar = make_branch(cls.store, "BZR")
        cls.owner = make_user(cls.store, Role.OWNER, default_branch=cls.main)
        cls.manager = make_user(cls.store, Role.MANAGER, branches=[cls.main])
        cls.cashier = make_user(cls.store, Role.CASHIER, branches=[cls.main], default_branch=cls.main)
        cls.jazz = PaymentAccount.objects.create(
            store=cls.store, name="JazzCash 0300", account_type="jazzcash"
        )
        cls.bank = PaymentAccount.objects.create(store=cls.store, name="Meezan", account_type="bank")
        piece = Unit.objects.get(store=cls.store, short_name="pc")
        meter = Unit.objects.get(store=cls.store, short_name="m")
        shirt = create_product_with_variants(
            user=cls.owner,
            branch=cls.main,
            data={
                "name": "Shirt",
                "article_no": "SH-1",
                "unit": piece.id,
                "sale_price": "1500",
                "cost_price": "900",
                "variants": [{"size": "M", "color": "White", "quantity": "10"}],
            },
        )
        lawn = create_product_with_variants(
            user=cls.owner,
            branch=cls.main,
            data={
                "name": "Lawn",
                "article_no": "LW-1",
                "unit": meter.id,
                "sale_price": "400",
                "variants": [{"size": "", "color": "Red", "quantity": "50"}],
            },
        )
        cls.shirt = shirt.variants.get()
        cls.lawn = lawn.variants.get()
        cls.other = make_store("Other")
        cls.other_branch = make_branch(cls.other, "MAIN")
        cls.other_owner = make_user(cls.other, Role.OWNER, default_branch=cls.other_branch)

    def client_for(self, user=None, branch=None):
        client = api_client_for(user or self.cashier)
        client.credentials(
            HTTP_AUTHORIZATION=client._credentials["HTTP_AUTHORIZATION"],
            HTTP_X_BRANCH_ID=str((branch or self.main).id),
        )
        return client

    def sale_payload(self, items=None, payments=None, **extra):
        payload = {
            "uuid": str(uuid.uuid4()),
            "items": items or [{"variant": self.shirt.id, "quantity": "2"}],
            "payments": payments if payments is not None else [{"method": "cash", "amount": "3000"}],
        }
        payload.update(extra)
        return payload

    def sell(self, user=None, branch=None, **kwargs):
        return self.client_for(user, branch).post(SALES, self.sale_payload(**kwargs), format="json")

    def stock(self, variant, branch=None):
        return stock_of(variant, branch or self.main)
