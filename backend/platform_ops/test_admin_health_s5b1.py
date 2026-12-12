from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from schools.models import School, SchoolRegistrationRequest
from .models import GovernanceRequest


class AdminHealthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(email="admin@s5b1.example.invalid", password="Test-only!1234")
        cls.dev = User.objects.create_user(email="dev@s5b1.example.invalid", password="Test-only!1234")
        PlatformRoleAssignment.objects.create(user=cls.admin, role="PLATFORM_ADMIN", is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.dev, role="PLATFORM_DEVELOPER", is_active=True)
        School.objects.create(name="S5B1 Active", code="S5B1A", is_active=True)
        School.objects.create(name="S5B1 Inactive", code="S5B1B", is_active=False)
        GovernanceRequest.objects.create(request_type="DEVELOPER_ACCESS", requested_by=cls.dev, title="Test request", reason="Test")
        SchoolRegistrationRequest.objects.create(requested_by=cls.dev, school_name="New school", school_code="S5B1NEW", registration_details="Test")

    def test_anonymous(self):
        self.assertEqual(self.client.get("/api/platform/admin/service-health/").status_code, 401)

    def test_developer_denied(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get("/api/platform/admin/service-health/").status_code, 403)

    def test_summary(self):
        self.client.force_login(self.admin)
        r = self.client.get("/api/platform/admin/dashboard/")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["summary"]["workspaces"], 2)
        self.assertEqual(d["summary"]["accounts"], 2)
        self.assertEqual(d["summary"]["pending_actions"], 2)
        self.assertEqual(d["statistics"]["inactive_schools"], 1)
        self.assertEqual(d["governance"]["audit_events"], sum(d["governance"]["audit_by_source"].values()))

    def test_health_unknown_provider(self):
        self.client.force_login(self.admin)
        r = self.client.get("/api/platform/admin/service-health/")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["provider_connected"])
        self.assertEqual(r.json()["platform_health"], "UNKNOWN")
        self.assertIn("no-store", r.headers["Cache-Control"])

    @patch("platform_ops.dashboard_service.database_health", return_value="UNAVAILABLE")
    def test_failed_probe(self, probe):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/api/platform/admin/service-health/").json()["platform_health"], "UNAVAILABLE")

    def test_revoked_admin(self):
        self.client.force_login(self.admin)
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.client.get("/api/platform/admin/service-health/").status_code, 403)
