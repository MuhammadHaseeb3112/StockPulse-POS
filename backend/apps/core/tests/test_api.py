from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.core.roles import Role
from apps.core.tests.factories import make_branch, make_store, make_user


class HealthTests(TestCase):
    def test_health_is_public(self):
        response = APIClient().get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": True})


class NotFoundTests(TestCase):
    def test_unknown_api_url_returns_error_shape(self):
        response = APIClient().get("/api/v1/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "not_found")


class AuthFlowTests(TestCase):
    def test_login_and_refresh(self):
        store = make_store()
        branch = make_branch(store, "MAIN")
        make_user(store, Role.CASHIER, branches=[branch], username="ali", password="Strong-pass-77")
        client = APIClient()

        response = client.post(
            "/api/v1/auth/login/", {"username": "ali", "password": "Strong-pass-77"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        tokens = response.json()
        self.assertIn("access", tokens)
        self.assertIn("refresh", tokens)

        response = client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("refresh", response.json(), "refresh tokens rotate")

        # The old refresh token is blacklisted after rotation.
        response = client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(response.status_code, 401)

    @override_settings(DEBUG=True)  # the schema is hidden in production (see test_lockout)
    def test_api_docs_schema_builds(self):
        response = APIClient().get("/api/schema/")
        self.assertEqual(response.status_code, 200)
