"""Store settings, branches, payment accounts, Super Admin store creation, PKR-only."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user
from apps.tenants.models import Branch, PaymentAccount, Store
from apps.tenants.services import create_store_with_owner


class TenantsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = make_store("Faran")
        cls.main = make_branch(cls.store, "MAIN")
        cls.bazar = make_branch(cls.store, "BAZAR")
        cls.owner = make_user(cls.store, Role.OWNER)
        cls.manager = make_user(cls.store, Role.MANAGER, branches=[cls.main])
        cls.cashier = make_user(cls.store, Role.CASHIER, branches=[cls.main])
        cls.other = make_store("Other")
        cls.other_branch = make_branch(cls.other, "MAIN")
        cls.other_account = PaymentAccount.objects.create(
            store=cls.other, name="Their bank", account_type="bank"
        )


class StoreSettingsTests(TenantsTestCase):
    def test_everyone_reads_own_store(self):
        for user in (self.owner, self.manager, self.cashier):
            body = api_client_for(user).get("/api/v1/store/").json()
            self.assertEqual(body["name"], "Faran")
            self.assertEqual(body["currency"], "PKR")
            self.assertEqual(body["cashier_max_discount_percent"], "10.00")

    def test_only_owner_changes_settings(self):
        payload = {"managers_can_see_cost": True, "cashier_max_discount_percent": "15"}
        self.assertEqual(
            api_client_for(self.manager).patch("/api/v1/store/", payload, format="json").status_code, 403
        )
        response = api_client_for(self.owner).patch("/api/v1/store/", payload, format="json")
        self.assertEqual(response.status_code, 200, response.json())
        self.store.refresh_from_db()
        self.assertTrue(self.store.managers_can_see_cost)
        self.assertEqual(self.store.cashier_max_discount_percent, Decimal("15.00"))

    def test_percent_limits(self):
        response = api_client_for(self.owner).patch(
            "/api/v1/store/", {"cashier_max_discount_percent": "150"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("cashier_max_discount_percent", response.json()["fields"])

    def test_currency_cannot_be_changed(self):
        api_client_for(self.owner).patch("/api/v1/store/", {"currency": "USD"}, format="json")
        self.store.refresh_from_db()
        self.assertEqual(self.store.currency, "PKR")

    def test_currency_is_always_pkr(self):
        store = Store.objects.create(name="X", currency="pkr")
        self.assertEqual(store.currency, "PKR")


class BranchTests(TenantsTestCase):
    def test_non_owner_sees_allowed_branches_only(self):
        rows = api_client_for(self.cashier).get("/api/v1/branches/").json()
        self.assertEqual([r["code"] for r in rows], ["MAIN"])

    def test_owner_sees_all_own_branches(self):
        rows = api_client_for(self.owner).get("/api/v1/branches/").json()
        self.assertEqual({r["code"] for r in rows}, {"MAIN", "BAZAR"})

    def test_owner_creates_branch(self):
        response = api_client_for(self.owner).post(
            "/api/v1/branches/", {"name": "Mall", "code": "mall"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(Branch.objects.get(pk=response.json()["id"]).store_id, self.store.id)
        self.assertEqual(response.json()["code"], "MALL")

    def test_duplicate_code(self):
        response = api_client_for(self.owner).post(
            "/api/v1/branches/", {"name": "Again", "code": "main"}, format="json"
        )
        self.assertEqual(response.json()["code"], "branch_code_taken")

    def test_manager_cannot_create_branch(self):
        response = api_client_for(self.manager).post(
            "/api/v1/branches/", {"name": "X", "code": "X"}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_last_active_branch_cannot_close(self):
        client = api_client_for(self.owner)
        self.assertEqual(
            client.patch(
                f"/api/v1/branches/{self.bazar.id}/", {"is_active": False}, format="json"
            ).status_code,
            200,
        )
        response = client.patch(f"/api/v1/branches/{self.main.id}/", {"is_active": False}, format="json")
        self.assertEqual(response.json()["code"], "last_active_branch")

    def test_other_store_branch_hidden(self):
        response = api_client_for(self.owner).patch(
            f"/api/v1/branches/{self.other_branch.id}/", {"name": "Hacked"}, format="json"
        )
        self.assertEqual(response.status_code, 404)


class PaymentAccountTests(TenantsTestCase):
    def test_owner_creates_and_everyone_reads(self):
        response = api_client_for(self.owner).post(
            "/api/v1/payment-accounts/",
            {"name": "Meezan – Owner", "account_type": "bank", "account_number": "0123"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        rows = api_client_for(self.cashier).get("/api/v1/payment-accounts/").json()
        self.assertEqual([r["name"] for r in rows], ["Meezan – Owner"])  # other store hidden

    def test_cashier_and_manager_cannot_create(self):
        for user in (self.cashier, self.manager):
            response = api_client_for(user).post(
                "/api/v1/payment-accounts/", {"name": "X", "account_type": "cash"}, format="json"
            )
            self.assertEqual(response.status_code, 403)

    def test_duplicate_name_in_store(self):
        client = api_client_for(self.owner)
        client.post(
            "/api/v1/payment-accounts/", {"name": "JazzCash", "account_type": "jazzcash"}, format="json"
        )
        response = client.post(
            "/api/v1/payment-accounts/", {"name": "jazzcash", "account_type": "jazzcash"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.json()["fields"])

    def test_same_name_allowed_in_other_store(self):
        response = api_client_for(self.owner).post(
            "/api/v1/payment-accounts/", {"name": "Their bank", "account_type": "bank"}, format="json"
        )
        self.assertEqual(response.status_code, 201)

    def test_no_delete(self):
        account = PaymentAccount.objects.create(store=self.store, name="Cash", account_type="cash")
        response = api_client_for(self.owner).delete(f"/api/v1/payment-accounts/{account.id}/")
        self.assertEqual(response.status_code, 405)


class CreateStoreWithOwnerTests(TestCase):
    def test_service_creates_everything(self):
        store, branch, owner, password = create_store_with_owner(
            store_name="Khan Cloth House", owner_username="khan", owner_first_name="Imran"
        )
        self.assertEqual(store.currency, "PKR")
        self.assertEqual(branch.code, "MAIN")
        self.assertEqual(owner.role, "owner")
        self.assertEqual(owner.store, store)
        self.assertEqual(owner.default_branch, branch)
        self.assertTrue(owner.must_change_password)
        self.assertTrue(owner.check_password(password))

    def test_admin_view(self):
        admin = User.objects.create_superuser("root", "r@x.com", "Root-pass-123")
        self.client.force_login(admin)
        url = reverse("admin:tenants_store_create_with_owner")
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(
            url,
            {
                "store_name": "Rehman Fabrics",
                "branch_name": "Main",
                "branch_code": "MAIN",
                "owner_username": "rehman",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Temporary password")
        self.assertTrue(
            User.objects.filter(username="rehman", role="owner", store__name="Rehman Fabrics").exists()
        )

    def test_admin_view_duplicate_username(self):
        admin = User.objects.create_superuser("root", "r@x.com", "Root-pass-123")
        self.client.force_login(admin)
        response = self.client.post(
            reverse("admin:tenants_store_create_with_owner"),
            {"store_name": "A", "branch_name": "Main", "branch_code": "MAIN", "owner_username": "root"},
        )
        self.assertContains(response, "already taken")
        self.assertFalse(Store.objects.filter(name="A").exists())

    def test_admin_changelist_has_button(self):
        admin = User.objects.create_superuser("root", "r@x.com", "Root-pass-123")
        self.client.force_login(admin)
        self.assertContains(
            self.client.get(reverse("admin:tenants_store_changelist")), "Create store + owner"
        )

    def test_admin_plain_add_is_blocked(self):
        """Stores are created only with an owner (custom view); the plain add form is off."""
        admin = User.objects.create_superuser("root", "r@x.com", "Root-pass-123")
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("admin:tenants_store_add")).status_code, 403)
        page = self.client.get(reverse("admin:tenants_store_changelist")).content.decode()
        self.assertNotIn(reverse("admin:tenants_store_add"), page)
