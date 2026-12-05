"""Login lockout (app and Django admin), admin path and hidden API docs."""

from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import User
from apps.core.roles import Role
from apps.core.tests.factories import make_branch, make_store, make_user

PASSWORD = "Strong-pass-77"
NO_THROTTLE = mock.patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"login": "1000/min"})


def api_login(username, password, ip="10.0.0.1"):
    return APIClient(REMOTE_ADDR=ip).post(
        "/api/v1/auth/login/", {"username": username, "password": password}, format="json"
    )


@NO_THROTTLE
class ApiLockoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.store = make_store("Faran Clothing")
        self.main = make_branch(self.store, "MAIN")
        self.owner = make_user(
            self.store, Role.OWNER, username="owner", password=PASSWORD, default_branch=self.main
        )

    def test_five_wrong_passwords_lock_the_username(self):
        for _ in range(5):
            self.assertEqual(api_login("owner", "wrong").status_code, 401)
        response = api_login("owner", PASSWORD)  # even the right password is refused now
        self.assertEqual(response.status_code, 429)
        body = response.json()
        self.assertEqual(body["code"], "too_many_attempts")
        self.assertEqual(body["message"], "Too many wrong passwords. Try again in 15 minutes.")

    def test_lock_is_per_username_and_case_insensitive(self):
        make_user(self.store, Role.CASHIER, branches=[self.main], username="ali", password=PASSWORD)
        for _ in range(5):
            api_login("OWNER", "wrong")
        self.assertEqual(api_login("owner", PASSWORD).status_code, 429)
        self.assertEqual(api_login("ali", PASSWORD).status_code, 200)

    def test_correct_login_resets_the_count(self):
        for _ in range(4):
            api_login("owner", "wrong")
        self.assertEqual(api_login("owner", PASSWORD).status_code, 200)
        for _ in range(4):
            api_login("owner", "wrong")
        self.assertEqual(api_login("owner", PASSWORD).status_code, 200)

    def test_lock_ends_after_the_lock_time(self):
        with override_settings(LOGIN_LOCK_SECONDS=1):
            for _ in range(5):
                api_login("owner", "wrong")
            self.assertEqual(api_login("owner", PASSWORD).status_code, 429)
        cache.clear()  # same as the 15 minutes passing
        self.assertEqual(api_login("owner", PASSWORD).status_code, 200)

    @override_settings(DEMO_MODE=True)
    def test_demo_logins_keep_working_on_the_demo_server(self):
        make_user(self.store, Role.CASHIER, branches=[self.main], username="demo_cashier", password=PASSWORD)
        for _ in range(8):
            api_login("demo_cashier", "wrong")
        self.assertEqual(api_login("demo_cashier", PASSWORD).status_code, 200)


class LoginRateTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_default_rate_is_5_per_minute(self):
        from django.conf import settings

        self.assertEqual(settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["login"], "5/min")

    def test_sixth_login_in_a_minute_from_one_ip_is_throttled(self):
        with mock.patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"login": "5/min"}):
            codes = [api_login(f"user{i}", "x", ip="10.0.0.9").status_code for i in range(6)]
        self.assertEqual(codes[:5], [401] * 5)
        self.assertEqual(codes[5], 429)


class AdminLockoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser("root", "root@example.com", PASSWORD)
        self.url = reverse("admin:login")

    def post(self, username, password, ip="10.0.0.5"):
        return self.client.post(self.url, {"username": username, "password": password}, REMOTE_ADDR=ip)

    def test_admin_is_locked_after_five_wrong_passwords(self):
        for _ in range(5):
            self.post("root", "wrong")
        response = self.post("root", PASSWORD)
        self.assertEqual(response.status_code, 200)  # form shown again, not logged in
        self.assertContains(response, "Too many wrong passwords")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_ip_is_locked_after_five_wrong_passwords(self):
        for i in range(5):
            self.post(f"guess{i}", "wrong", ip="10.0.0.7")
        other = User.objects.create_superuser("boss", "boss@example.com", PASSWORD)
        response = self.post(other.username, PASSWORD, ip="10.0.0.7")
        self.assertContains(response, "Too many wrong passwords")
        # Another IP with the right password still works.
        response = self.post(other.username, PASSWORD, ip="10.0.0.8")
        self.assertEqual(response.status_code, 302)

    def test_right_password_logs_in_and_resets(self):
        for _ in range(4):
            self.post("root", "wrong")
        self.assertEqual(self.post("root", PASSWORD).status_code, 302)

    def test_admin_lock_does_not_block_the_app_login(self):
        store = make_store("Faran Clothing")
        branch = make_branch(store, "MAIN")
        make_user(store, Role.OWNER, username="shopowner", password=PASSWORD, default_branch=branch)
        for _ in range(5):
            self.post("shopowner", "wrong")
        with NO_THROTTLE:
            self.assertEqual(api_login("shopowner", PASSWORD).status_code, 200)


class AdminPathTests(TestCase):
    def test_admin_url_comes_from_settings(self):
        from django.conf import settings

        self.assertEqual(reverse("admin:index"), "/" + settings.ADMIN_URL)

    def test_bad_admin_url_is_refused(self):
        import importlib

        from django.core.exceptions import ImproperlyConfigured

        import config.settings as config_settings

        for bad in ("api/", "two/parts/", "bad path/"):
            with mock.patch.dict("os.environ", {"ADMIN_URL": bad}), self.assertRaises(ImproperlyConfigured):
                importlib.reload(config_settings)
        importlib.reload(config_settings)  # back to normal


class ApiDocsTests(TestCase):
    @override_settings(DEBUG=False)
    def test_schema_and_docs_are_hidden_in_production(self):
        for url in ("/api/schema/", "/api/docs/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    @override_settings(DEBUG=False)
    def test_shop_users_cannot_see_the_docs_in_production(self):
        store = make_store("Faran Clothing")
        owner = make_user(store, Role.OWNER, username="owner", password=PASSWORD)
        self.client.force_login(owner)
        self.assertEqual(self.client.get("/api/schema/").status_code, 404)

    @override_settings(DEBUG=False)
    def test_staff_logged_in_to_admin_can_see_the_docs(self):
        admin = User.objects.create_superuser("root", "root@example.com", PASSWORD)
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)

    @override_settings(DEBUG=True)
    def test_open_in_development(self):
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)
