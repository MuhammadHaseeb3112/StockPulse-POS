from django.http import Http404
from django.test import SimpleTestCase, TestCase
from rest_framework import exceptions, serializers
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessError, api_exception_handler


class ExceptionHandlerTests(SimpleTestCase):
    def assertShape(self, response):
        self.assertEqual(set(response.data), {"code", "message", "fields"})

    def test_business_error(self):
        response = api_exception_handler(
            BusinessError("Not enough stock.", "insufficient_stock", fields={"quantity": ["Too much."]}), {}
        )
        self.assertEqual(response.status_code, 400)
        self.assertShape(response)
        self.assertEqual(response.data["code"], "insufficient_stock")
        self.assertEqual(response.data["message"], "Not enough stock.")
        self.assertEqual(response.data["fields"], {"quantity": ["Too much."]})

    def test_business_error_custom_status(self):
        response = api_exception_handler(BusinessError("No.", "branch_not_allowed", status_code=403), {})
        self.assertEqual(response.status_code, 403)

    def test_validation_error_fields(self):
        class S(serializers.Serializer):
            name = serializers.CharField()
            price = serializers.DecimalField(max_digits=12, decimal_places=2)

        s = S(data={"price": "abc"})
        s.is_valid()
        response = api_exception_handler(exceptions.ValidationError(s.errors), {})
        self.assertEqual(response.status_code, 400)
        self.assertShape(response)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertIn("name", response.data["fields"])
        self.assertIn("price", response.data["fields"])

    def test_non_field_errors_become_message(self):
        exc = exceptions.ValidationError({"non_field_errors": ["Bill total is wrong."]})
        response = api_exception_handler(exc, {})
        self.assertEqual(response.data["message"], "Bill total is wrong.")
        self.assertEqual(response.data["fields"], {})

    def test_not_found_and_permission(self):
        self.assertEqual(api_exception_handler(Http404(), {}).data["code"], "not_found")
        response = api_exception_handler(exceptions.PermissionDenied(), {})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "permission_denied")

    def test_unexpected_error_is_safe(self):
        with self.assertLogs("apps.core.exceptions", level="ERROR"):
            response = api_exception_handler(ZeroDivisionError("secret detail"), {})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data["code"], "server_error")
        self.assertNotIn("secret", response.data["message"])


class ErrorShapeApiTests(TestCase):
    def test_bad_login_returns_error_shape(self):
        response = APIClient().post("/api/v1/auth/login/", {"username": "x", "password": "y"}, format="json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(set(response.json()), {"code", "message", "fields"})

    def test_invalid_refresh_token_returns_error_shape(self):
        response = APIClient().post("/api/v1/auth/refresh/", {"refresh": "bad"}, format="json")
        self.assertEqual(response.status_code, 401)
        body = response.json()
        self.assertEqual(set(body), {"code", "message", "fields"})
        self.assertEqual(body["code"], "token_not_valid")
        self.assertTrue(body["message"])

    def test_refresh_without_token_is_validation_error(self):
        response = APIClient().post("/api/v1/auth/refresh/", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "validation_error")
        self.assertIn("refresh", response.json()["fields"])
