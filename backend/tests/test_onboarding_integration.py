
import json

from django.contrib.auth import get_user_model
from django.test import TestCase, Client

from accounts.models import PlatformRoleAssignment

from schools.models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
    SchoolRegistrationRequest,
)


User = get_user_model()


class OnboardingIntegrationTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.requester = User.objects.create_user(
            email="requester@example.com",
            password="TestPassword!2026",
            first_name="School",
            last_name="Requester",
            is_active=True,
            is_email_verified=True,
            registration_pending=False,
        )

        cls.platform_admin = User.objects.create_user(
            email="platformadmin@test.com",
            password="TestPassword!2026",
            is_active=True,
            is_email_verified=True,
        )

        PlatformRoleAssignment.objects.create(
            user=cls.platform_admin,
            role=PlatformRoleAssignment.Role.PLATFORM_ADMIN,
            is_active=True,
        )

        cls.developer = User.objects.create_user(
            email="developer@test.com",
            password="TestPassword!2026",
            is_active=True,
            is_email_verified=True,
        )

        PlatformRoleAssignment.objects.create(
            user=cls.developer,
            role=PlatformRoleAssignment.Role.PLATFORM_DEVELOPER,
            is_active=True,
        )

        cls.unverified_user = User.objects.create_user(
            email="unverified@test.com",
            password="TestPassword!2026",
            is_active=True,
            is_email_verified=False,
        )

    def setUp(self):

        self.client = Client()

        self.registration_url = (
            "/api/schools/registration/"
        )

        self.registration_data = {
            "school_name": "Integration Test Academy",
            "school_code": "TEST001",
            "registration_details": (
                "School registration integration test."
            ),
        }

    def post_json(self, url, data):

        return self.client.post(
            url,
            data=json.dumps(data),
            content_type="application/json",
        )

    def create_registration(self, user=None):

        return SchoolRegistrationRequest.objects.create(
            requested_by=user or self.requester,
            school_name="Integration Test Academy",
            school_code="TEST001",
            registration_details="Integration test request.",
        )

    def review_url(self, record):

        return (
            "/api/platform/admin/school-registrations/"
            f"{record.pk}/review/"
        )

    # ==========================================
    # GLOBAL ACCOUNT REGISTRATION
    # ==========================================

    def test_registration_creates_pending_account(self):

        response = self.post_json(
            "/api/auth/register/",
            {
                "first_name": "New",
                "last_name": "Student",
                "email": "newstudent@test.com",
            },
        )

        self.assertEqual(response.status_code, 202)

        user = User.objects.get(
            email="newstudent@test.com",
        )

        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)
        self.assertTrue(user.registration_pending)
        self.assertFalse(user.has_usable_password())

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=user,
            ).exists()
        )

        self.assertFalse(
            PlatformRoleAssignment.objects.filter(
                user=user,
            ).exists()
        )

    def test_duplicate_email_does_not_create_account(self):

        payload = {
            "first_name": "Duplicate",
            "last_name": "Account",
            "email": self.requester.email,
        }

        response = self.post_json(
            "/api/auth/register/",
            payload,
        )

        self.assertEqual(response.status_code, 202)

        self.assertEqual(
            User.objects.filter(
                email__iexact=self.requester.email,
            ).count(),
            1,
        )

    def test_public_registration_rejects_role_injection(self):

        response = self.post_json(
            "/api/auth/register/",
            {
                "first_name": "Unauthorized",
                "last_name": "User",
                "email": "unauthorized@test.com",
                "is_superuser": True,
                "platform_role": "PLATFORM_ADMIN",
            },
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            User.objects.filter(
                email="unauthorized@test.com",
            ).exists()
        )

    # ==========================================
    # SCHOOL REGISTRATION SUBMISSION
    # ==========================================

    def test_verified_user_can_submit_registration(self):

        self.client.force_login(self.requester)

        response = self.post_json(
            self.registration_url,
            self.registration_data,
        )

        self.assertEqual(response.status_code, 201)

        record = SchoolRegistrationRequest.objects.get(
            school_code="TEST001",
        )

        self.assertEqual(
            record.status,
            SchoolRegistrationRequest.Status.PENDING,
        )

        self.assertEqual(
            record.requested_by_id,
            self.requester.pk,
        )

        self.assertIsNone(record.approved_school_id)

        self.assertFalse(
            School.objects.filter(
                code="TEST001",
            ).exists()
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.requester,
            ).exists()
        )

    def test_anonymous_registration_is_rejected(self):

        response = self.post_json(
            self.registration_url,
            self.registration_data,
        )

        self.assertEqual(response.status_code, 401)

    def test_unverified_registration_is_rejected(self):

        self.client.force_login(self.unverified_user)

        response = self.post_json(
            self.registration_url,
            self.registration_data,
        )

        self.assertEqual(response.status_code, 403)

        self.assertFalse(
            SchoolRegistrationRequest.objects.exists()
        )

    def test_duplicate_pending_registration_is_rejected(self):

        self.create_registration()

        self.client.force_login(self.requester)

        response = self.post_json(
            self.registration_url,
            self.registration_data,
        )

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            SchoolRegistrationRequest.objects.count(),
            1,
        )

    def test_existing_school_code_is_rejected(self):

        School.objects.create(
            name="Existing Academy",
            code="TEST001",
            is_active=True,
        )

        self.client.force_login(self.requester)

        response = self.post_json(
            self.registration_url,
            self.registration_data,
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # REGISTRATION PRIVACY
    # ==========================================

    def test_user_can_only_view_own_registrations(self):

        record = self.create_registration()

        self.client.force_login(self.requester)

        response = self.client.get(
            "/api/schools/registration/me/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)

        self.assertEqual(
            response.json()["registrations"][0]["id"],
            record.pk,
        )

        self.client.force_login(self.developer)

        response = self.client.get(
            "/api/schools/registration/me/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 0)

    def test_platform_admin_can_view_registration_queue(self):

        self.create_registration()

        self.client.force_login(self.platform_admin)

        response = self.client.get(
            "/api/platform/admin/school-registrations/"
            "?status=PENDING"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)

    def test_developer_cannot_view_registration_queue(self):

        self.create_registration()

        self.client.force_login(self.developer)

        response = self.client.get(
            "/api/platform/admin/school-registrations/"
        )

        self.assertEqual(response.status_code, 403)

    # ==========================================
    # SCHOOL REGISTRATION APPROVAL
    # ==========================================

    def test_approval_creates_school_membership_and_role(self):

        record = self.create_registration()

        self.client.force_login(self.platform_admin)

        response = self.post_json(
            self.review_url(record),
            {
                "action": "APPROVE",
                "reason": "School identity verified.",
            },
        )

        self.assertEqual(response.status_code, 200)

        record.refresh_from_db()

        self.assertEqual(
            record.status,
            SchoolRegistrationRequest.Status.APPROVED,
        )

        self.assertEqual(
            record.reviewed_by_id,
            self.platform_admin.pk,
        )

        school = School.objects.get(
            code="TEST001",
        )

        self.assertTrue(school.is_active)

        self.assertEqual(
            record.approved_school_id,
            school.pk,
        )

        membership = SchoolMembership.objects.get(
            user=self.requester,
            school=school,
        )

        self.assertEqual(
            membership.status,
            SchoolMembership.Status.ACTIVE,
        )

        self.assertTrue(
            SchoolRoleAssignment.objects.filter(
                membership=membership,
                role=SchoolRoleAssignment.Role.SCHOOL_ADMIN,
                is_active=True,
            ).exists()
        )

        self.assertFalse(
            PlatformRoleAssignment.objects.filter(
                user=self.requester,
            ).exists()
        )

    def test_rejection_does_not_create_school(self):

        record = self.create_registration()

        self.client.force_login(self.platform_admin)

        response = self.post_json(
            self.review_url(record),
            {
                "action": "REJECT",
                "reason": "Insufficient registration details.",
            },
        )

        self.assertEqual(response.status_code, 200)

        record.refresh_from_db()

        self.assertEqual(
            record.status,
            SchoolRegistrationRequest.Status.REJECTED,
        )

        self.assertIsNone(record.approved_school_id)

        self.assertFalse(
            School.objects.filter(
                code="TEST001",
            ).exists()
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.requester,
            ).exists()
        )

    def test_ordinary_user_cannot_approve_registration(self):

        record = self.create_registration()

        self.client.force_login(self.requester)

        response = self.post_json(
            self.review_url(record),
            {
                "action": "APPROVE",
                "reason": "Unauthorized approval.",
            },
        )

        self.assertEqual(response.status_code, 403)

        record.refresh_from_db()

        self.assertEqual(
            record.status,
            SchoolRegistrationRequest.Status.PENDING,
        )

    def test_developer_cannot_approve_registration(self):

        record = self.create_registration()

        self.client.force_login(self.developer)

        response = self.post_json(
            self.review_url(record),
            {
                "action": "APPROVE",
                "reason": "Unauthorized developer approval.",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.assertFalse(
            School.objects.filter(
                code="TEST001",
            ).exists()
        )

    def test_platform_admin_cannot_approve_own_request(self):

        record = self.create_registration(
            user=self.platform_admin,
        )

        self.client.force_login(self.platform_admin)

        response = self.post_json(
            self.review_url(record),
            {
                "action": "APPROVE",
                "reason": "Self approval attempt.",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_registration_cannot_be_approved_twice(self):

        record = self.create_registration()

        self.client.force_login(self.platform_admin)

        payload = {
            "action": "APPROVE",
            "reason": "School identity verified.",
        }

        first_response = self.post_json(
            self.review_url(record),
            payload,
        )

        self.assertEqual(first_response.status_code, 200)

        second_response = self.post_json(
            self.review_url(record),
            payload,
        )

        self.assertEqual(second_response.status_code, 409)

        self.assertEqual(
            School.objects.filter(
                code="TEST001",
            ).count(),
            1,
        )

    def test_inactive_requester_cannot_receive_approval(self):

        record = self.create_registration()

        self.requester.is_active = False

        self.requester.save(
            update_fields=["is_active"],
        )

        self.client.force_login(self.platform_admin)

        response = self.post_json(
            self.review_url(record),
            {
                "action": "APPROVE",
                "reason": "Approval attempt.",
            },
        )

        self.assertEqual(response.status_code, 409)

        self.assertFalse(
            School.objects.filter(
                code="TEST001",
            ).exists()
        )

    # ==========================================
    # CSRF SECURITY
    # ==========================================

    def test_registration_requires_csrf_token(self):

        secure_client = Client(
            enforce_csrf_checks=True,
        )

        secure_client.force_login(self.requester)

        response = secure_client.post(
            self.registration_url,
            data=json.dumps(self.registration_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
