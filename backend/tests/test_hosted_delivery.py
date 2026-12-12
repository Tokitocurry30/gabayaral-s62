"""Hosted delivery uses the existing application authorization boundary."""
from unittest.mock import patch

from django.core import mail
from django.db import DatabaseError
from django.test import Client, TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts import recovery_views
from accounts.services.email_verification import send_verification_email
from assessments.submission_storage import store_file, SubmissionError
from tests import test_s61_workspace_database as workspace


@override_settings(GABAYARAL_ENVIRONMENT="PRODUCTION", GABAYARAL_HOSTED_FRONTEND=True,
                   GABAYARAL_PUBLIC_ORIGIN="https://testserver",
                   MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
class HostedWorkspaceTests(TestCase):
    def test_guarded_role_dashboard(self):
        workspace.WorkspaceDatabaseTests.setUpTestData()
        fixture = workspace.WorkspaceDatabaseTests()
        for role in workspace.ROLES:
            c = fixture.signed_in(role)
            if role in workspace.SCHOOL:
                fixture.select(c, fixture.school)
            for target in workspace.ROLES:
                url = "/pages/" + target.lower().replace("_", "-") + "/dashboard.html"
                self.assertEqual(c.get(url).status_code, 200 if role == target else 403)
                self.assertEqual(Client().get(url).status_code, 401)
            self.assertEqual(c.get("/s61/workspace/" + role + "/").status_code, 404)

    def test_readiness_failure_and_unconfigured_upload(self):
        with patch("config.views.connection.cursor", side_effect=DatabaseError("synthetic detail")):
            response = self.client.get("/api/health/ready/")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"status": "unavailable"})
        with override_settings(PRIVATE_SUBMISSION_ROOT=None), self.assertRaises(SubmissionError) as error:
            store_file(SimpleUploadedFile("fixture.pdf", b"%PDF-fixture"))
        self.assertEqual(error.exception.status, 503)

    def test_canonical_mail_links(self):
        workspace.WorkspaceDatabaseTests.setUpTestData()
        user = workspace.WorkspaceDatabaseTests.users["TEACHER"]
        send_verification_email(user, "fixture-code")
        with self.captureOnCommitCallbacks(execute=True), patch.object(recovery_views, "cooldown", return_value=True):
            recovery_views.dispatch_recovery(user.email)
        self.assertEqual(len(mail.outbox), 2)
        for msg, page in zip(mail.outbox, ("verify-email", "reset-password")):
            link = f"https://testserver/pages/auth/{page}.html"
            self.assertIn(link, msg.body)
            self.assertNotIn(link + "?", msg.body)
            self.assertEqual(msg.to, [user.email])
            response = self.client.get(f"/pages/auth/{page}.html")
            self.assertEqual(response.status_code, 200)
            list(response.streaming_content)
