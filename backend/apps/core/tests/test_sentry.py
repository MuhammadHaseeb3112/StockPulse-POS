"""Error reports sent to Sentry never contain passwords, tokens or phone numbers."""

from django.test import SimpleTestCase

from apps.core.sentry import REDACTED, clean_dsn, init_sentry, scrub_event


class ScrubTests(SimpleTestCase):
    def test_passwords_tokens_and_phones_are_removed(self):
        event = {
            "request": {
                "url": "https://shop.example/api/v1/auth/login/",
                "headers": {"Authorization": "Bearer abc.def", "Cookie": "x=1", "User-Agent": "Chrome"},
                "cookies": {"sessionid": "s3cret"},
                "data": {
                    "username": "ali",
                    "password": "Strong-pass-77",
                    "refresh": "eyJ.token",
                    "customer_phone": "03001234567",
                    "note": "call +92 300 1234567 or 0321-7654321",
                    "items": [{"variant": 1, "quantity": "2"}],
                },
            },
            "message": "Customer 03451234567 not found",
            "exception": {"values": [{"type": "ValueError", "value": "bad phone 923001112233"}]},
            "user": {"id": 7, "username": "ali", "email": "a@b.c", "ip_address": "1.2.3.4"},
            "breadcrumbs": {"values": [{"message": "POST with new_password", "data": {"token": "t"}}]},
        }
        out = scrub_event(event)
        data = out["request"]["data"]
        self.assertEqual(data["password"], REDACTED)
        self.assertEqual(data["refresh"], REDACTED)
        self.assertEqual(data["customer_phone"], REDACTED)
        self.assertEqual(data["username"], "ali")
        self.assertEqual(data["items"], [{"variant": 1, "quantity": "2"}])
        self.assertNotIn("0321", data["note"])
        self.assertNotIn("300 1234567", data["note"])
        self.assertEqual(out["request"]["headers"]["Authorization"], REDACTED)
        self.assertEqual(out["request"]["headers"]["Cookie"], REDACTED)
        self.assertEqual(out["request"]["headers"]["User-Agent"], "Chrome")
        self.assertNotIn("cookies", out["request"])
        self.assertNotIn("03451234567", out["message"])
        self.assertNotIn("923001112233", out["exception"]["values"][0]["value"])
        self.assertEqual(out["user"], {"id": 7})
        self.assertEqual(out["breadcrumbs"]["values"][0]["data"]["token"], REDACTED)

    def test_sentry_is_off_without_a_dsn(self):
        import sentry_sdk
        from django.conf import settings

        self.assertEqual(settings.SENTRY_DSN, "")
        self.assertFalse(sentry_sdk.is_initialized())


class DsnTests(SimpleTestCase):
    GOOD = "https://abc123@o1.ingest.us.sentry.io/42"

    def test_pasted_dsn_is_cleaned(self):
        for pasted in [
            self.GOOD,
            f" {self.GOOD} ",
            f'"{self.GOOD}"',
            f'"{self.GOOD}",',
            f'dsn="{self.GOOD}",',
            f"'{self.GOOD}'",
        ]:
            self.assertEqual(clean_dsn(pasted), self.GOOD, pasted)

    def test_bad_dsn_does_not_stop_the_app(self):
        import sentry_sdk

        with self.assertLogs("apps.core.sentry", level="WARNING"):
            self.assertFalse(init_sentry("not a dsn", environment="test"))
        self.assertFalse(sentry_sdk.is_initialized())
