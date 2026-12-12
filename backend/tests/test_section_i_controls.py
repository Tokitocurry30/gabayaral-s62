"""Regression tests for shared authentication budgets, access logging and private caching."""
import logging
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage
from django.test import Client, TestCase
from django.utils import timezone

from accounts.attempt_limits import BUDGETS, WINDOW, consume
from accounts.models import AuthAttemptWindow
from config.log_filters import AccessLogFilter
from config.mail_backend import UnconfiguredEmailBackend


class SecurityControlTests(TestCase):
    def test_public_authentication_budgets(self):
        routes = ("login", "register", "verify-email", "resend-verification",
                  "forgot-password", "reset-password")
        # Use an incomplete, synthetic request. The limiter runs before any account work.
        with patch.dict(BUDGETS, {key: (2, 2) for key in BUDGETS}):
            for route in routes:
                path = f"/api/auth/{route}/"
                for _ in range(2):
                    self.assertNotEqual(self.client.post(path, {}, content_type="application/json").status_code, 429)
                denied = Client().post(path, {}, content_type="application/json")
                self.assertEqual(denied.status_code, 429, route)
                self.assertGreater(int(denied["Retry-After"]), 0)
                self.assertEqual(denied["Cache-Control"], "no-store")

    def test_account_scope_and_expiry(self):
        now = timezone.now()
        with patch.dict(BUDGETS, {"login": (10, 1)}), patch("accounts.attempt_limits.timezone.now", return_value=now):
            self.client.post("/api/auth/login/", {"email": "Learner@example.invalid"}, content_type="application/json")
            limited = Client(REMOTE_ADDR="192.0.2.23").post(
                "/api/auth/login/", {"email": "learner@example.invalid"}, content_type="application/json")
            self.assertEqual(limited.status_code, 429)
        self.assertEqual(consume("login", "account", "learner@example.invalid", 1, now + WINDOW), 0)
        self.assertTrue(all(len(k) == 64 for k in AuthAttemptWindow.objects.values_list("key", flat=True)))

    def test_private_cache_and_public_documents(self):
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response["Cache-Control"], "no-store")
        for path in ("/", "/pages/auth/login.html"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            csp = response["Content-Security-Policy"]
            self.assertIn("object-src 'none'", csp)
            self.assertIn("frame-ancestors 'none'", csp)
            self.assertNotIn("unsafe-inline", csp.split("script-src ")[1].split(";")[0])
            self.assertEqual(response["X-Content-Type-Options"], "nosniff")
            if response.streaming:
                list(response.streaming_content)

    def test_access_log_omits_query(self):
        record = logging.LogRecord("django.server", logging.INFO, "", 0, "%s %s %s",
                                   ("GET /pages/auth/reset-password.html?token=synthetic-marker HTTP/1.1", 200, 10), None)
        self.assertTrue(AccessLogFilter().filter(record))
        self.assertEqual(record.getMessage(), "GET /pages/auth/reset-password.html HTTP/1.1 200 10")

    def test_unconfigured_mailer_does_not_print_messages(self):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertRaises(ImproperlyConfigured):
            UnconfiguredEmailBackend().send_messages([EmailMessage("Synthetic check", "private sample")])
        self.assertEqual(output.getvalue(), "")
