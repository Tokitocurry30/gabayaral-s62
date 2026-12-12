from django.db import models
from schools.models import School
from schools.models import SchoolMembership

# ==========================================
# GRADE LEVEL SPACE
# ==========================================

class GradeLevelSpace(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="grade_levels",
    )

    name = models.CharField(max_length=100)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="unique_school_grade_level",
            )
        ]

    def __str__(self):
        return f"{self.school.name} - {self.name}"


# ==========================================
# SECTION
# ==========================================

class Section(models.Model):

    grade_level = models.ForeignKey(
        GradeLevelSpace,
        on_delete=models.PROTECT,
        related_name="sections",
    )

    name = models.CharField(max_length=100)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["grade_level", "name"],
                name="unique_grade_level_section",
            )
        ]

    def __str__(self):
        return f"{self.grade_level.name} - {self.name}"


# ==========================================
# SUBJECT
# ==========================================

class Subject(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="subjects",
    )

    name = models.CharField(max_length=150)

    code = models.CharField(max_length=50)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "code"],
                name="unique_school_subject_code",
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


# ==========================================
# SUBJECT OFFERING
# ==========================================

class SubjectOffering(models.Model):

    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name="subject_offerings",
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="offerings",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["section", "subject"],
                name="unique_section_subject_offering",
            )
        ]

    def __str__(self):
        return f"{self.section} - {self.subject.name}"

    # ==========================================
# TEACHER ASSIGNMENT
# ==========================================

class TeacherAssignment(models.Model):

    membership = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="teacher_assignments",
    )

    subject_offering = models.ForeignKey(
        SubjectOffering,
        on_delete=models.PROTECT,
        related_name="teacher_assignments",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "subject_offering"],
                name="unique_teacher_subject_offering",
            )
        ]

    def __str__(self):
        return (
            f"{self.membership.user.email} - "
            f"{self.subject_offering}"
        )

    # ==========================================
# STUDENT SECTION ENROLLMENT
# ==========================================

class StudentSectionEnrollment(models.Model):

    membership = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="section_enrollments",
    )

    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name="student_section_enrollments",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "section"],
                name="unique_student_section_enrollment",
            )
        ]

    def __str__(self):
        return f"{self.membership.user.email} - {self.section}"


# ==========================================
# STUDENT SUBJECT ENROLLMENT
# ==========================================

class StudentEnrollment(models.Model):

    section_enrollment = models.ForeignKey(
        StudentSectionEnrollment,
        on_delete=models.PROTECT,
        related_name="subject_enrollments",
    )

    subject_offering = models.ForeignKey(
        SubjectOffering,
        on_delete=models.PROTECT,
        related_name="student_enrollments",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["section_enrollment", "subject_offering"],
                name="unique_student_subject_enrollment",
            )
        ]

    def __str__(self):
        return (
            f"{self.section_enrollment.membership.user.email}"
            f" - {self.subject_offering}"
        )

    # ==========================================
# STUDENT AND PARENT ACCESS CODES
# ==========================================

class AccessCode(models.Model):

    class CodeType(models.TextChoices):
        STUDENT = "STUDENT", "Student Join Code"
        PARENT = "PARENT", "Parent Section Code"

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="access_codes",
    )

    created_by = models.ForeignKey(
        "schools.SchoolMembership",
        on_delete=models.PROTECT,
        related_name="created_access_codes",
    )

    code_type = models.CharField(
        max_length=10,
        choices=CodeType.choices,
    )

    code_hash = models.CharField(
        max_length=64,
        unique=True,
    )

    subject_offering = models.ForeignKey(
        SubjectOffering,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="access_codes",
    )

    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="access_codes",
    )

    is_active = models.BooleanField(default=True)

    expires_at = models.DateTimeField()

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_by = models.ForeignKey(
        "schools.SchoolMembership",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revoked_access_codes",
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

            models.CheckConstraint(
                condition=(
                    models.Q(
                        code_type="STUDENT",
                        subject_offering__isnull=False,
                        section__isnull=True,
                    )
                    |
                    models.Q(
                        code_type="PARENT",
                        subject_offering__isnull=True,
                        section__isnull=False,
                    )
                ),
                name="valid_access_code_scope",
            ),

            models.UniqueConstraint(
                fields=["subject_offering"],
                condition=models.Q(
                    code_type="STUDENT",
                    is_active=True,
                ),
                name="unique_active_student_code",
            ),

            models.UniqueConstraint(
                fields=["section"],
                condition=models.Q(
                    code_type="PARENT",
                    is_active=True,
                ),
                name="unique_active_parent_code",
            ),
        ]

    def __str__(self):

        return f"{self.code_type} - {self.pk}"

    # ==========================================
# SCHOOL MANAGEMENT HISTORY
# ==========================================

class SchoolManagementHistory(models.Model):

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="management_history",
    )

    actor = models.ForeignKey(
        "schools.SchoolMembership",
        on_delete=models.PROTECT,
        related_name="management_actions",
    )

    resource_type = models.CharField(max_length=50)

    resource_id = models.PositiveBigIntegerField()

    action = models.CharField(max_length=30)

    previous_data = models.JSONField(default=dict)

    new_data = models.JSONField(default=dict)

    reason = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        ordering = ["-created_at", "-pk"]

        indexes = [
            models.Index(
                fields=["school", "resource_type", "resource_id"]
            ),
        ]