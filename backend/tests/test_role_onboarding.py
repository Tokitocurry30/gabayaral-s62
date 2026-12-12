
import json

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from accounts.models import EmailVerificationToken

from accounts.services.email_verification import (
    hash_verification_token,
)

from schools.models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
    GuardianConnectionRequest,
    GuardianStudentLink,
)

from academics.models import (
    GradeLevelSpace,
    Section,
    Subject,
    SubjectOffering,
    AccessCode,
    StudentSectionEnrollment,
    StudentEnrollment,
)

from academics.access_code_service import hash_access_code


User = get_user_model()


class RoleOnboardingTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.school = School.objects.create(
            name="Test Academy",
            code="ONBOARD001",
            is_active=True,
        )

        cls.admin = User.objects.create_user(
            email="admin@onboarding.test",
            password="SecurePassword!2026",
            is_active=True,
            is_email_verified=True,
        )

        cls.admin_membership = (
            SchoolMembership.objects.create(
                user=cls.admin,
                school=cls.school,
                status=SchoolMembership.Status.ACTIVE,
            )
        )

        SchoolRoleAssignment.objects.create(
            membership=cls.admin_membership,
            role=SchoolRoleAssignment.Role.SCHOOL_ADMIN,
            is_active=True,
        )

        cls.grade = GradeLevelSpace.objects.create(
            school=cls.school,
            name="Grade 7",
            is_active=True,
        )

        cls.section = Section.objects.create(
            grade_level=cls.grade,
            name="Section A",
            is_active=True,
        )

        cls.subject = Subject.objects.create(
            school=cls.school,
            name="Mathematics",
            code="MATH001",
            is_active=True,
        )

        cls.offering = SubjectOffering.objects.create(
            section=cls.section,
            subject=cls.subject,
            is_active=True,
        )

        cls.student = User.objects.create_user(
            email="student@onboarding.test",
            password="SecurePassword!2026",
            is_active=True,
            is_email_verified=True,
        )

        cls.parent = User.objects.create_user(
            email="parent@onboarding.test",
            password="SecurePassword!2026",
            is_active=True,
            is_email_verified=True,
        )

        cls.student_code = "TEST-STUDENT-CODE"

        cls.student_access_code = AccessCode.objects.create(
            school=cls.school,
            created_by=cls.admin_membership,
            code_type=AccessCode.CodeType.STUDENT,
            code_hash=hash_access_code(cls.student_code),
            subject_offering=cls.offering,
            is_active=True,
            expires_at=timezone.now() + timedelta(days=1),
        )

        cls.parent_code = "TEST-PARENT-CODE"

        cls.parent_access_code = AccessCode.objects.create(
            school=cls.school,
            created_by=cls.admin_membership,
            code_type=AccessCode.CodeType.PARENT,
            code_hash=hash_access_code(cls.parent_code),
            section=cls.section,
            is_active=True,
            expires_at=timezone.now() + timedelta(days=1),
        )

    # ==========================================
    # SHARED HELPERS
    # ==========================================

    def post_json(self, url, data):

        return self.client.post(
            url,
            data=json.dumps(data),
            content_type="application/json",
        )

    def create_pending_account(self):

        user = User(
            email="pending@onboarding.test",
            first_name="Pending",
            last_name="Account",
            is_active=False,
            is_email_verified=False,
            registration_pending=True,
        )

        user.set_unusable_password()
        user.save()

        return user

    def create_verification_token(
        self,
        user,
        expired=False,
    ):

        raw_token = "TEST-EMAIL-VERIFICATION-TOKEN"

        expiry = timezone.now() + timedelta(
            hours=-1 if expired else 1,
        )

        record = EmailVerificationToken.objects.create(
            user=user,
            email=user.email,
            token_hash=hash_verification_token(raw_token),
            expires_at=expiry,
        )

        return raw_token, record

    def verify_account(self, token):

        return self.post_json(
            "/api/auth/verify-email/",
            {
                "token": token,
                "password": "VerifiedPassword!2026",
                "confirm_password": "VerifiedPassword!2026",
            },
        )

    def join_student(self, code=None):

        return self.post_json(
            "/api/academics/student/join-code/",
            {
                "access_code": code or self.student_code,
            },
        )

    def create_student_placement(self):

        membership = SchoolMembership.objects.create(
            user=self.student,
            school=self.school,
            status=SchoolMembership.Status.ACTIVE,
        )

        SchoolRoleAssignment.objects.create(
            membership=membership,
            role=SchoolRoleAssignment.Role.STUDENT,
            is_active=True,
        )

        return StudentSectionEnrollment.objects.create(
            membership=membership,
            section=self.section,
            is_active=True,
        )

    def connect_parent(self, placement_id):

        return self.post_json(
            "/api/academics/parent/section-code/",
            {
                "access_code": self.parent_code,
                "section_enrollment_id": placement_id,
                "relationship": "Mother",
            },
        )

    # ==========================================
    # EMAIL VERIFICATION
    # ==========================================

    def test_valid_email_verification(self):

        user = self.create_pending_account()

        token, record = self.create_verification_token(
            user,
        )

        response = self.verify_account(token)

        self.assertEqual(response.status_code, 200)

        user.refresh_from_db()
        record.refresh_from_db()

        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)
        self.assertFalse(user.registration_pending)

        self.assertIsNotNone(user.email_verified_at)
        self.assertIsNotNone(record.used_at)

        self.assertTrue(
            user.check_password(
                "VerifiedPassword!2026",
            )
        )

    def test_expired_verification_token(self):

        user = self.create_pending_account()

        token, record = self.create_verification_token(
            user,
            expired=True,
        )

        response = self.verify_account(token)

        self.assertEqual(response.status_code, 400)

        user.refresh_from_db()
        record.refresh_from_db()

        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)
        self.assertIsNone(record.used_at)

    def test_verification_token_cannot_be_reused(self):

        user = self.create_pending_account()

        token, record = self.create_verification_token(
            user,
        )

        first_response = self.verify_account(token)

        self.assertEqual(
            first_response.status_code,
            200,
        )

        second_response = self.verify_account(token)

        self.assertEqual(
            second_response.status_code,
            400,
        )

    def test_invalid_verification_token(self):

        response = self.verify_account(
            "INVALID-TOKEN",
        )

        self.assertEqual(response.status_code, 400)

    def test_pending_account_cannot_login(self):

        user = self.create_pending_account()

        response = self.post_json(
            "/api/auth/login/",
            {
                "email": user.email,
                "password": "VerifiedPassword!2026",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_verified_account_can_login(self):

        user = self.create_pending_account()

        token, record = self.create_verification_token(
            user,
        )

        verification = self.verify_account(token)

        self.assertEqual(
            verification.status_code,
            200,
        )

        response = self.post_json(
            "/api/auth/login/",
            {
                "email": user.email,
                "password": "VerifiedPassword!2026",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            self.client.session.get("_auth_user_id"),
            str(user.pk),
        )

    def test_resend_verification_creates_token(self):

        user = self.create_pending_account()

        response = self.post_json(
            "/api/auth/resend-verification/",
            {
                "email": user.email,
            },
        )

        self.assertEqual(response.status_code, 202)

        self.assertTrue(
            EmailVerificationToken.objects.filter(
                user=user,
                used_at__isnull=True,
                revoked_at__isnull=True,
            ).exists()
        )

    def test_resend_does_not_disclose_account(self):

        existing = self.post_json(
            "/api/auth/resend-verification/",
            {
                "email": self.student.email,
            },
        )

        unknown = self.post_json(
            "/api/auth/resend-verification/",
            {
                "email": "unknown@onboarding.test",
            },
        )

        self.assertEqual(existing.status_code, 202)
        self.assertEqual(unknown.status_code, 202)

        self.assertEqual(
            existing.json(),
            unknown.json(),
        )

    # ==========================================
    # STUDENT ONBOARDING
    # ==========================================

    def test_first_time_student_onboarding(self):

        self.client.force_login(self.student)

        response = self.join_student()

        self.assertEqual(response.status_code, 201)

        membership = SchoolMembership.objects.get(
            user=self.student,
            school=self.school,
        )

        self.assertEqual(
            membership.status,
            SchoolMembership.Status.ACTIVE,
        )

        self.assertTrue(
            SchoolRoleAssignment.objects.filter(
                membership=membership,
                role=SchoolRoleAssignment.Role.STUDENT,
                is_active=True,
            ).exists()
        )

        placement = StudentSectionEnrollment.objects.get(
            membership=membership,
            section=self.section,
        )

        self.assertTrue(placement.is_active)

        self.assertTrue(
            StudentEnrollment.objects.filter(
                section_enrollment=placement,
                subject_offering=self.offering,
                is_active=True,
            ).exists()
        )

    def test_duplicate_student_enrollment(self):

        self.client.force_login(self.student)

        first = self.join_student()
        second = self.join_student()

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)

        self.assertEqual(
            StudentEnrollment.objects.filter(
                section_enrollment__membership__user=(
                    self.student
                ),
                subject_offering=self.offering,
            ).count(),
            1,
        )

    def test_invalid_student_code(self):

        self.client.force_login(self.student)

        response = self.join_student(
            "INVALID-STUDENT-CODE",
        )

        self.assertEqual(response.status_code, 404)

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.student,
            ).exists()
        )

    def test_expired_student_code(self):

        self.student_access_code.expires_at = (
            timezone.now() - timedelta(hours=1)
        )

        self.student_access_code.save(
            update_fields=["expires_at"],
        )

        self.client.force_login(self.student)

        response = self.join_student()

        self.assertEqual(response.status_code, 404)

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.student,
            ).exists()
        )

    def test_unverified_student_cannot_onboard(self):

        self.student.is_email_verified = False

        self.student.save(
            update_fields=["is_email_verified"],
        )

        self.client.force_login(self.student)

        response = self.join_student()

        self.assertEqual(response.status_code, 403)

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.student,
            ).exists()
        )

    def test_suspended_student_cannot_restore_membership(self):

        membership = SchoolMembership.objects.create(
            user=self.student,
            school=self.school,
            status=SchoolMembership.Status.SUSPENDED,
        )

        SchoolRoleAssignment.objects.create(
            membership=membership,
            role=SchoolRoleAssignment.Role.STUDENT,
            is_active=True,
        )

        self.client.force_login(self.student)

        response = self.join_student()

        self.assertEqual(response.status_code, 403)

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            SchoolMembership.Status.SUSPENDED,
        )

    def test_student_code_cannot_grant_admin_role(self):

        self.client.force_login(self.student)

        response = self.post_json(
            "/api/academics/student/join-code/",
            {
                "access_code": self.student_code,
                "role": "SCHOOL_ADMIN",
            },
        )

        self.assertEqual(response.status_code, 201)

        self.assertFalse(
            SchoolRoleAssignment.objects.filter(
                membership__user=self.student,
                role=SchoolRoleAssignment.Role.SCHOOL_ADMIN,
            ).exists()
        )

    # ==========================================
    # PARENT ONBOARDING
    # ==========================================

    def test_first_time_parent_onboarding(self):

        placement = self.create_student_placement()

        self.client.force_login(self.parent)

        response = self.connect_parent(
            placement.pk,
        )

        self.assertEqual(response.status_code, 202)

        membership = SchoolMembership.objects.get(
            user=self.parent,
            school=self.school,
        )

        self.assertTrue(
            SchoolRoleAssignment.objects.filter(
                membership=membership,
                role=SchoolRoleAssignment.Role.PARENT,
                is_active=True,
            ).exists()
        )

        self.assertTrue(
            GuardianConnectionRequest.objects.filter(
                guardian=membership,
                section_enrollment=placement,
                status=(
                    GuardianConnectionRequest.Status.PENDING
                ),
            ).exists()
        )

        self.assertFalse(
            GuardianStudentLink.objects.filter(
                guardian=membership,
                section_enrollment=placement,
            ).exists()
        )

    def test_duplicate_parent_request(self):

        placement = self.create_student_placement()

        self.client.force_login(self.parent)

        first = self.connect_parent(placement.pk)
        second = self.connect_parent(placement.pk)

        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)

        self.assertEqual(
            GuardianConnectionRequest.objects.filter(
                guardian__user=self.parent,
                section_enrollment=placement,
                status=(
                    GuardianConnectionRequest.Status.PENDING
                ),
            ).count(),
            1,
        )

    def test_invalid_child_reference_creates_no_membership(self):

        self.client.force_login(self.parent)

        response = self.connect_parent(999999)

        self.assertEqual(response.status_code, 202)

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.parent,
            ).exists()
        )

        self.assertFalse(
            GuardianConnectionRequest.objects.filter(
                guardian__user=self.parent,
            ).exists()
        )

    def test_cross_school_parent_connection_is_blocked(self):

        other_school = School.objects.create(
            name="Other Academy",
            code="OTHER001",
            is_active=True,
        )

        other_grade = GradeLevelSpace.objects.create(
            school=other_school,
            name="Grade 7",
            is_active=True,
        )

        other_section = Section.objects.create(
            grade_level=other_grade,
            name="Section B",
            is_active=True,
        )

        membership = SchoolMembership.objects.create(
            user=self.student,
            school=other_school,
            status=SchoolMembership.Status.ACTIVE,
        )

        SchoolRoleAssignment.objects.create(
            membership=membership,
            role=SchoolRoleAssignment.Role.STUDENT,
            is_active=True,
        )

        placement = StudentSectionEnrollment.objects.create(
            membership=membership,
            section=other_section,
            is_active=True,
        )

        self.client.force_login(self.parent)

        response = self.connect_parent(
            placement.pk,
        )

        self.assertEqual(response.status_code, 202)

        self.assertFalse(
            GuardianConnectionRequest.objects.filter(
                guardian__user=self.parent,
            ).exists()
        )

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.parent,
            ).exists()
        )

    def test_unverified_parent_cannot_onboard(self):

        placement = self.create_student_placement()

        self.parent.is_email_verified = False

        self.parent.save(
            update_fields=["is_email_verified"],
        )

        self.client.force_login(self.parent)

        response = self.connect_parent(
            placement.pk,
        )

        self.assertEqual(response.status_code, 202)

        self.assertFalse(
            SchoolMembership.objects.filter(
                user=self.parent,
            ).exists()
        )

    # ==========================================
    # AUTHENTICATION SECURITY
    # ==========================================

    def test_anonymous_student_redemption(self):

        response = self.join_student()

        self.assertEqual(response.status_code, 401)

    def test_anonymous_parent_redemption(self):

        response = self.connect_parent(1)

        self.assertEqual(response.status_code, 401)
