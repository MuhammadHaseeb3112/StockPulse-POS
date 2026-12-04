"""Login, refresh, me, change password, logout, inactive store, must-change-password gate."""

from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.core.roles import Role
from apps.core.tests.factories import api_client_for, make_branch, make_store, make_user

PASSWORD = "Strong-pass-77"


class AuthTestCase(TestCase):
    def setUp(self):
        cache.clear()  # login throttle
        self.store = make_store("Faran Clothing")
        self.main = make_branch(self.store, "MAIN")
        self.bazar = make_branch(self.store, "BAZAR")
        self.owner = make_user(
            self.store, Role.OWNER, username="owner", password=PASSWORD, default_branch=self.main
        )
        self.cashier = make_user(
            self.store, Role.CASHIER, branches=[self.main], username="ali", password=PASSWORD
        )

    def login(self, username, password=PASSWORD):
        return APIClient().post(
            "/api/v1/auth/login/", {"username": username, "password": password}, format="json"
        )


class LoginTests(AuthTestCase):
    def test_login_returns_tokens_and_flag(self):
        response = self.login("owner")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["access"] and body["refresh"])
        self.assertIs(body["must_change_password"], False)

    def test_wrong_password(self):
        response = self.login("owner", "nope")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "no_active_account")

    def test_inactive_store_cannot_login(self):
        self.store.is_active = False
        self.store.save()
        response = self.login("owner")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "store_inactive")

    def test_user_without_store_cannot_login(self):
        User.objects.create_user("floating", password=PASSWORD)
        response = self.login("floating")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "no_store")

    def test_super_admin_cannot_use_app(self):
        User.objects.create_superuser("root", "r@x.com", PASSWORD)
        self.assertEqual(self.login("root").json()["code"], "no_store")

    def test_login_is_rate_limited(self):
        for _ in range(20):
            self.login("owner", "wrong")
        self.assertEqual(self.login("owner").status_code, 429)


class InactiveStoreTests(AuthTestCase):
    def test_existing_token_stops_working_when_store_is_turned_off(self):
        client = api_client_for(self.cashier)
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 200)
        self.store.is_active = False
        self.store.save()
        response = client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "store_inactive")

    def test_refresh_blocked_for_inactive_store(self):
        refresh = str(RefreshToken.for_user(self.cashier))
        self.store.is_active = False
        self.store.save()
        response = APIClient().post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "store_inactive")

    def test_deactivated_user_is_blocked(self):
        client = api_client_for(self.cashier)
        self.cashier.is_active = False
        self.cashier.save()
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 401)


class MeTests(AuthTestCase):
    def test_me_for_owner(self):
        body = api_client_for(self.owner).get("/api/v1/auth/me/").json()
        self.assertEqual(body["username"], "owner")
        self.assertEqual(body["role"], "owner")
        self.assertEqual(body["store"]["name"], "Faran Clothing")
        self.assertEqual(body["store"]["currency"], "PKR")
        self.assertEqual({b["code"] for b in body["branches"]}, {"MAIN", "BAZAR"})
        self.assertEqual(body["default_branch"], self.main.id)
        perms = body["permissions"]
        self.assertTrue(perms["is_owner"] and perms["can_see_cost"] and perms["can_edit_store"])

    def test_me_for_cashier(self):
        body = api_client_for(self.cashier).get("/api/v1/auth/me/").json()
        self.assertEqual([b["code"] for b in body["branches"]], ["MAIN"])
        perms = body["permissions"]
        self.assertFalse(perms["is_manager"])
        self.assertFalse(perms["can_see_cost"])
        self.assertTrue(perms["can_give_credit"])  # store default: cashiers can give credit
        self.assertFalse(perms["can_manage_staff"])

    def test_manager_cost_follows_store_setting(self):
        manager = make_user(self.store, Role.MANAGER, branches=[self.main])
        self.assertFalse(
            api_client_for(manager).get("/api/v1/auth/me/").json()["permissions"]["can_see_cost"]
        )
        self.store.managers_can_see_cost = True
        self.store.save()
        self.assertTrue(api_client_for(manager).get("/api/v1/auth/me/").json()["permissions"]["can_see_cost"])

    def test_update_own_profile(self):
        client = api_client_for(self.cashier)
        response = client.patch("/api/v1/auth/me/", {"first_name": "Ali", "phone": "0300"}, format="json")
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["first_name"], "Ali")

    def test_cannot_set_default_branch_outside_allowed(self):
        response = api_client_for(self.cashier).patch(
            "/api/v1/auth/me/", {"default_branch": self.bazar.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_default_branch")

    def test_me_needs_login(self):
        response = APIClient().get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "not_authenticated")


class MustChangePasswordTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.cashier.must_change_password = True
        self.cashier.save()

    def test_login_says_password_must_change(self):
        self.assertIs(self.login("ali").json()["must_change_password"], True)

    def test_other_endpoints_blocked_until_changed(self):
        client = api_client_for(self.cashier)
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 200)
        response = client.get("/api/v1/store/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "password_change_required")

    def test_change_password_unlocks_and_returns_tokens(self):
        client = api_client_for(self.cashier)
        response = client.post(
            "/api/v1/auth/change-password/",
            {"old_password": PASSWORD, "new_password": "Brand-new-pass-99"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.json())
        tokens = response.json()
        self.cashier.refresh_from_db()
        self.assertFalse(self.cashier.must_change_password)
        self.assertTrue(self.cashier.check_password("Brand-new-pass-99"))

        new_client = APIClient()
        new_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(new_client.get("/api/v1/store/").status_code, 200)


class ChangePasswordTests(AuthTestCase):
    url = "/api/v1/auth/change-password/"

    def test_wrong_old_password(self):
        response = api_client_for(self.owner).post(
            self.url, {"old_password": "bad", "new_password": "Brand-new-pass-99"}, format="json"
        )
        self.assertEqual(response.json()["code"], "wrong_password")

    def test_weak_password(self):
        response = api_client_for(self.owner).post(
            self.url, {"old_password": PASSWORD, "new_password": "12345678"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "weak_password")

    def test_same_password(self):
        response = api_client_for(self.owner).post(
            self.url, {"old_password": PASSWORD, "new_password": PASSWORD}, format="json"
        )
        self.assertEqual(response.json()["code"], "same_password")

    def test_old_sessions_end_after_change(self):
        old_client = api_client_for(self.owner)
        old_refresh = old_client.refresh_token
        # Pretend the old token was issued a while ago.
        User.objects.filter(pk=self.owner.pk).update(tokens_valid_after=None)
        old_token = RefreshToken(old_refresh)
        old_token["iat"] = int((timezone.now() - timedelta(minutes=5)).timestamp())
        old_access = old_token.access_token
        old_access["iat"] = old_token["iat"]

        api_client_for(self.owner).post(
            self.url, {"old_password": PASSWORD, "new_password": "Brand-new-pass-99"}, format="json"
        )

        stale = APIClient()
        stale.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        response = stale.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "session_ended")
        response = APIClient().post("/api/v1/auth/refresh/", {"refresh": str(old_token)}, format="json")
        self.assertEqual(response.status_code, 401)


class LogoutTests(AuthTestCase):
    def test_logout_blacklists_refresh(self):
        client = api_client_for(self.owner)
        response = client.post("/api/v1/auth/logout/", {"refresh": client.refresh_token}, format="json")
        self.assertEqual(response.status_code, 204)
        response = APIClient().post("/api/v1/auth/refresh/", {"refresh": client.refresh_token}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_cannot_logout_someone_else(self):
        other = api_client_for(self.cashier)
        response = api_client_for(self.owner).post(
            "/api/v1/auth/logout/", {"refresh": other.refresh_token}, format="json"
        )
        self.assertEqual(response.json()["code"], "invalid_token")
