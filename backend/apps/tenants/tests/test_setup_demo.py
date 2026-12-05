"""setup_demo command, demo mode (no password changes) and real client IP behind the proxies."""

from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.settings import api_settings
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import User
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for
from apps.tenants.demo import DEMO_PASSWORD
from apps.tenants.models import DemoRecord, Store

LOGIN = "/api/v1/auth/login/"


def run(*args):
    out = StringIO()
    call_command("setup_demo", *args, stdout=out)
    return out.getvalue()


class SetupDemoTests(TestCase):
    def test_creates_store_owner_staff_and_data_once(self):
        out = run()
        owner = User.objects.get(username="demo")
        self.assertEqual((owner.role, owner.must_change_password), (Role.OWNER, False))
        self.assertTrue(owner.check_password(DEMO_PASSWORD))
        self.assertEqual(owner.store.name, "Kapra Bazaar (Demo)")
        self.assertIn("Demo logins", out)
        staff = User.objects.filter(store=owner.store).exclude(pk=owner.pk)
        self.assertEqual(set(staff.values_list("role", flat=True)), {Role.MANAGER, Role.CASHIER})
        rows = DemoRecord.objects.filter(store=owner.store).count()
        self.assertGreater(rows, 0)

        owner.set_password("Changed-pass-1")
        owner.save()
        out = run()
        self.assertIn("already there", out)
        self.assertEqual(Store.objects.count(), 1)
        self.assertEqual(DemoRecord.objects.filter(store=owner.store).count(), rows)
        owner.refresh_from_db()
        self.assertTrue(owner.check_password(DEMO_PASSWORD))

    def test_demo_logins_work(self):
        run("--username", "showroom", "--store", "Shoe Corner (Demo)", "--type", "both")
        cache.clear()
        r = APIClient().post(LOGIN, {"username": "showroom", "password": DEMO_PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200, r.json())
        self.assertFalse(r.json()["must_change_password"])
        self.assertEqual(User.objects.get(username="showroom").store.store_type, "both")

    def test_refuses_a_non_owner(self):
        run()
        cashier = User.objects.filter(role=Role.CASHIER).first()
        with self.assertRaisesMessage(Exception, "not a store owner"):
            run("--username", cashier.username)


class DemoModeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        run()
        cls.owner = User.objects.get(username="demo")
        cls.cashier = User.objects.filter(store=cls.owner.store, role=Role.CASHIER).first()

    @override_settings(DEMO_MODE=True)
    def test_passwords_cannot_change_in_demo(self):
        client = api_client_for(self.owner)
        r = client.post(
            "/api/v1/auth/change-password/",
            {"old_password": DEMO_PASSWORD, "new_password": "New-strong-pass-9"},
            format="json",
        )
        self.assertEqual((r.status_code, r.json()["code"]), (403, "demo_mode"))
        r = client.post(f"/api/v1/auth/users/{self.cashier.pk}/reset-password/")
        self.assertEqual((r.status_code, r.json()["code"]), (403, "demo_mode"))
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password(DEMO_PASSWORD))

    def test_passwords_change_normally_without_demo_mode(self):
        r = api_client_for(self.owner).post(
            "/api/v1/auth/change-password/",
            {"old_password": DEMO_PASSWORD, "new_password": "New-strong-pass-9"},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.json())


class ProxyClientIpTests(TestCase):
    """Behind Caddy → nginx the login limit must count each shop's own IP, not the proxy's."""

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def login(self, xff):
        return APIClient().post(
            LOGIN,
            {"username": "nobody", "password": "x"},
            format="json",
            HTTP_X_FORWARDED_FOR=xff,
            REMOTE_ADDR="172.18.0.5",
        )

    def test_limit_is_per_client_ip(self):
        rest = {**api_settings.user_settings, "NUM_PROXIES": 2}
        rates = mock.patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"login": "2/min"})
        with override_settings(REST_FRAMEWORK=rest), rates:
            self.assertEqual(self.login("39.32.1.1, 172.18.0.3").status_code, 401)
            self.assertEqual(self.login("39.32.1.1, 172.18.0.3").status_code, 401)
            self.assertEqual(self.login("39.32.1.1, 172.18.0.3").status_code, 429)
            # Another shop behind the same proxies is not blocked.
            self.assertEqual(self.login("110.93.2.2, 172.18.0.3").status_code, 401)
