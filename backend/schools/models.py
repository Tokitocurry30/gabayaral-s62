from django.conf import settings
from django.db import models
from django.db import models

# ==========================================
# SCHOOL
# ==========================================

class School(models.Model):

    name = models.CharField(max_length=255)

    code = models.CharField(
        max_length=50,
        unique=True,
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ==========================================
# SCHOOL MEMBERSHIP
# ==========================================

class SchoolMembership(models.Model):

    class Status(models.TextChoices):

        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        INACTIVE = "INACTIVE", "Inactive"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="school_memberships",
    )

    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="memberships",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=["user", "school"],
                name="unique_user_school_membership",
            )
        ]

    def __str__(self):
        return f"{self.user.email} - {self.school.name}"


# ==========================================
# SCHOOL ROLE ASSIGNMENT
# ==========================================

class SchoolRoleAssignment(models.Model):

    class Role(models.TextChoices):

        SCHOOL_ADMIN = "SCHOOL_ADMIN", "School Admin"
        TEACHER = "TEACHER", "Teacher"
        STUDENT = "STUDENT", "Student"
        PARENT = "PARENT", "Parent / Guardian"

    membership = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="role_assignments",
    )

    role = models.CharField(
        max_length=30,
        choices=Role.choices,
    )

    is_active = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=["membership", "role"],
                name="unique_membership_role",
            )
        ]

    def __str__(self):
        return f"{self.membership} - {self.role}"

    # ==========================================
# GUARDIAN CONNECTION REQUEST
# ==========================================

class GuardianConnectionRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    guardian = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="guardian_connection_requests",
    )

    section_enrollment = models.ForeignKey(
        "academics.StudentSectionEnrollment",
        on_delete=models.PROTECT,
        related_name="guardian_requests",
    )

    relationship = models.CharField(max_length=50)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    reviewed_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_guardian_requests",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["guardian", "section_enrollment"],
                condition=models.Q(status="PENDING"),
                name="unique_pending_guardian_request",
            )
        ]


# ==========================================
# VERIFIED GUARDIAN-STUDENT LINK
# ==========================================

class GuardianStudentLink(models.Model):

    guardian = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="guardian_student_links",
    )

    section_enrollment = models.ForeignKey(
        "academics.StudentSectionEnrollment",
        on_delete=models.PROTECT,
        related_name="guardian_links",
    )

    relationship = models.CharField(max_length=50)

    verified_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="verified_guardian_links",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["guardian", "section_enrollment"],
                name="unique_guardian_student_link",
            )
        ]

    # ==========================================
# TEACHER INVITATION
# ==========================================

class TeacherInvitation(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"

    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="teacher_invitations",
    )

    invited_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="issued_teacher_invitations",
    )

    email = models.EmailField()

    token_hash = models.CharField(
        max_length=64,
        unique=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    expires_at = models.DateTimeField()

    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="revoked_teacher_invitations",
        null=True,
        blank=True,
    )

    revocation_reason = models.TextField(
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["school", "email"],
                condition=models.Q(status="PENDING"),
                name="unique_pending_teacher_invitation",
            )
        ]

    def __str__(self):
        return f"{self.email} - {self.status}"


# ==========================================
# TEACHER INVITATION OFFERINGS
# ==========================================

class TeacherInvitationOffering(models.Model):

    invitation = models.ForeignKey(
        TeacherInvitation,
        on_delete=models.PROTECT,
        related_name="offerings",
    )

    subject_offering = models.ForeignKey(
        "academics.SubjectOffering",
        on_delete=models.PROTECT,
        related_name="teacher_invitation_targets",
    )

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "invitation",
                    "subject_offering",
                ],
                name="unique_teacher_invitation_offering",
            )
        ]

    # ==========================================
# GUARDIAN REQUEST REFERRAL
# ==========================================

class GuardianRequestReferral(models.Model):

    connection_request = models.OneToOneField(
        GuardianConnectionRequest,
        on_delete=models.PROTECT,
        related_name="referral",
    )

    referred_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="guardian_referrals",
    )

    reason = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    resolved_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="resolved_guardian_referrals",
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

    
# ==========================================
# SCHOOL WORKSPACE REGISTRATION
# ==========================================

class SchoolRegistrationRequest(models.Model):

    class Status(models.TextChoices):

        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="school_registration_requests",
    )

    school_name = models.CharField(max_length=255)

    school_code = models.CharField(max_length=50)

    registration_details = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    approved_school = models.OneToOneField(
        School,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="registration_request",
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_school_registrations",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    review_reason = models.TextField(
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [

            models.UniqueConstraint(
                fields=["school_code"],
                condition=models.Q(status="PENDING"),
                name="unique_pending_school_registration",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="APPROVED",
                        approved_school__isnull=False,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                    |
                    models.Q(
                        status="PENDING",
                        approved_school__isnull=True,
                        reviewed_by__isnull=True,
                        reviewed_at__isnull=True,
                    )
                    |
                    models.Q(
                        status="REJECTED",
                        approved_school__isnull=True,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                ),
                name="valid_school_registration_state",
            ),
        ]

    def __str__(self):

        return f"{self.school_name} - {self.status}"
