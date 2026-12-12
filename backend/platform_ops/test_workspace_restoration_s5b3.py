from django.test import TestCase
from django.contrib.auth import get_user_model
from accounts.models import PlatformRoleAssignment
from schools.models import School
from .models import GovernanceRequest


class WorkspaceRestorationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(email="s5b3-admin@example.com", password="test-password-123", is_active=True)
        cls.other = User.objects.create_user(email="s5b3-other@example.com", password="test-password-123", is_active=True)
        cls.dev = User.objects.create_user(email="s5b3-dev@example.com", password="test-password-123", is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.admin, role="PLATFORM_ADMIN", is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.dev, role="PLATFORM_DEVELOPER", is_active=True)
        cls.school = School.objects.create(name="Inactive test school", code="S5B3", is_active=False)
        from schools.models import SchoolMembership
        membership = SchoolMembership.objects.create(user=cls.other, school=cls.school, status="ACTIVE")
        cls.prior = GovernanceRequest.objects.create(request_type="WORKSPACE_DEACTIVATION", requested_by=cls.other, requester_membership=membership,
            school=cls.school, title="Deactivate", reason="Test", status="EXECUTED", execution_result="SUCCESS")
        cls.restore = GovernanceRequest.objects.create(request_type="WORKSPACE_RESTORATION", requested_by=cls.other, school=cls.school,
            prior_deactivation=cls.prior, title="Restore", reason="Test")

    def test_anonymous_denied(self):
        self.assertEqual(self.client.get(f"/api/platform/admin/schools/{self.school.pk}/").status_code, 401)

    def test_developer_denied(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(f"/api/platform/admin/schools/{self.school.pk}/").status_code, 403)
        self.assertEqual(self.client.get("/api/platform/admin/restoration-requests/").status_code, 403)

    def test_admin_detail_no_restore(self):
        self.client.force_login(self.admin)
        response = self.client.get(f"/api/platform/admin/schools/{self.school.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["latest_successful_deactivation"]["id"], self.prior.pk)
        self.assertFalse(response.json()["restoration_readiness"]["access_revalidation_complete"])
        self.school.refresh_from_db()
        self.assertFalse(self.school.is_active)

    def test_queue_and_filter(self):
        self.client.force_login(self.admin)
        response = self.client.get("/api/platform/admin/restoration-requests/?status=PENDING")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["requests"][0]["prior_deactivation_id"], self.prior.pk)
        self.assertEqual(self.client.get("/api/platform/admin/restoration-requests/?status=BAD").status_code, 400)

    def test_legacy_review_cannot_approve_restoration(self):
        self.client.force_login(self.admin)
        response = self.client.post(f"/api/platform/admin/requests/{self.restore.pk}/review/", {"decision":"APPROVE", "reason":"Test"}, content_type="application/json")
        self.assertEqual(response.status_code, 409)
        self.restore.refresh_from_db()
        self.assertEqual(self.restore.status, "PENDING")

    def test_intake_requires_valid_body(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post("/api/platform/admin/restoration-requests/", {}, content_type="application/json").status_code, 400)
