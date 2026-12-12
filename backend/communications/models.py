from django.db import models

from schools.models import SchoolMembership

from academics.models import (
    SubjectOffering,
    StudentEnrollment,
)


# ==========================================
# ANNOUNCEMENT
# ==========================================

class Announcement(models.Model):

    author = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="announcements",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Announcement {self.pk}"


# ==========================================
# ANNOUNCEMENT VERSION
# ==========================================

class AnnouncementVersion(models.Model):

    announcement = models.ForeignKey(
        Announcement,
        on_delete=models.PROTECT,
        related_name="versions",
    )

    version_number = models.PositiveIntegerField(default=1)

    title = models.CharField(max_length=255)

    content = models.TextField()

    requires_parent_acknowledgment = models.BooleanField(
        default=False,
    )

    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["announcement", "version_number"],
                name="unique_announcement_version",
            )
        ]

    def __str__(self):
        return self.title


# ==========================================
# ANNOUNCEMENT TARGET
# ==========================================

class AnnouncementTarget(models.Model):

    version = models.ForeignKey(
        AnnouncementVersion,
        on_delete=models.PROTECT,
        related_name="targets",
    )

    subject_offering = models.ForeignKey(
        SubjectOffering,
        on_delete=models.PROTECT,
        related_name="announcement_targets",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["version", "subject_offering"],
                name="unique_announcement_target",
            )
        ]


# ==========================================
# ANNOUNCEMENT READ
# ==========================================

class AnnouncementRead(models.Model):

    version = models.ForeignKey(
        AnnouncementVersion,
        on_delete=models.PROTECT,
        related_name="reads",
    )

    enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.PROTECT,
        related_name="announcement_reads",
    )

    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["version", "enrollment"],
                name="unique_announcement_enrollment_read",
            )
        ]

    # ==========================================
# PARENT ACKNOWLEDGMENT
# ==========================================

class ParentAcknowledgment(models.Model):

    version = models.ForeignKey(
        AnnouncementVersion,
        on_delete=models.PROTECT,
        related_name="parent_acknowledgments",
    )

    guardian_link = models.ForeignKey(
        "schools.GuardianStudentLink",
        on_delete=models.PROTECT,
        related_name="acknowledgments",
    )

    acknowledged_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["version", "guardian_link"],
                name="unique_parent_version_acknowledgment",
            )
        ]
    # ==========================================
# NOTIFICATION EVENT
# ==========================================

class NotificationEvent(models.Model):

    class EventType(models.TextChoices):

        ACTIVITY_GRADE_RELEASED = "ACTIVITY_GRADE_RELEASED", "Activity grade released"
        ACTIVITY_FEEDBACK_RELEASED = "ACTIVITY_FEEDBACK_RELEASED", "Activity feedback released"
        REVISION_REQUESTED = "REVISION_REQUESTED", "Revision requested"
        GRADE_REVIEW_REQUESTED = "GRADE_REVIEW_REQUESTED", "Grade review requested"
        GRADE_REVIEW_RESOLVED = "GRADE_REVIEW_RESOLVED", "Grade review resolved"
        ACTIVITY_DEADLINE = "ACTIVITY_DEADLINE", "Activity deadline reminder"
        QUIZ_DEADLINE = "QUIZ_DEADLINE", "Quiz deadline reminder"
        REVISION_DEADLINE = "REVISION_DEADLINE", "Revision deadline reminder"
        ANNOUNCEMENT = "ANNOUNCEMENT", "Announcement"
        ACTIVITY = "ACTIVITY", "Activity"
        QUIZ = "QUIZ", "Quiz"
        GRADE_RELEASED = "GRADE_RELEASED", "Grade Released"
        FEEDBACK_RELEASED = "FEEDBACK_RELEASED", "Feedback Released"

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="notification_events",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
    )

    title = models.CharField(max_length=255)

    message = models.TextField()

    idempotency_key = models.CharField(
        max_length=255,
        unique=True,
    )

    announcement_version = models.ForeignKey(
        "communications.AnnouncementVersion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notification_events",
    )

    activity = models.ForeignKey(
        "assessments.Activity",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notification_events",
    )

    quiz_version = models.ForeignKey(
        "assessments.QuizVersion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notification_events",
    )

    quiz_attempt = models.ForeignKey(
        "assessments.QuizAttempt",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notification_events",
    )

    grade_record = models.ForeignKey("assessments.GradeRecord", on_delete=models.PROTECT, null=True, blank=True, related_name="notification_events")

    revision_request = models.ForeignKey("assessments.RevisionRequest", on_delete=models.PROTECT, null=True, blank=True, related_name="notification_events")

    grade_review = models.ForeignKey("assessments.GradeReviewRequest", on_delete=models.PROTECT, null=True, blank=True, related_name="notification_events")

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(event_type__in=['ANNOUNCEMENT'], announcement_version__isnull=False, activity__isnull=True, quiz_version__isnull=True, quiz_attempt__isnull=True, grade_record__isnull=True, revision_request__isnull=True, grade_review__isnull=True) |
                    models.Q(event_type__in=['ACTIVITY', 'ACTIVITY_DEADLINE'], announcement_version__isnull=True, activity__isnull=False, quiz_version__isnull=True, quiz_attempt__isnull=True, grade_record__isnull=True, revision_request__isnull=True, grade_review__isnull=True) |
                    models.Q(event_type__in=['QUIZ', 'QUIZ_DEADLINE'], announcement_version__isnull=True, activity__isnull=True, quiz_version__isnull=False, quiz_attempt__isnull=True, grade_record__isnull=True, revision_request__isnull=True, grade_review__isnull=True) |
                    models.Q(event_type__in=['GRADE_RELEASED', 'FEEDBACK_RELEASED'], announcement_version__isnull=True, activity__isnull=True, quiz_version__isnull=True, quiz_attempt__isnull=False, grade_record__isnull=True, revision_request__isnull=True, grade_review__isnull=True) |
                    models.Q(event_type__in=['ACTIVITY_GRADE_RELEASED', 'ACTIVITY_FEEDBACK_RELEASED'], announcement_version__isnull=True, activity__isnull=True, quiz_version__isnull=True, quiz_attempt__isnull=True, grade_record__isnull=False, revision_request__isnull=True, grade_review__isnull=True) |
                    models.Q(event_type__in=['REVISION_REQUESTED', 'REVISION_DEADLINE'], announcement_version__isnull=True, activity__isnull=True, quiz_version__isnull=True, quiz_attempt__isnull=True, grade_record__isnull=True, revision_request__isnull=False, grade_review__isnull=True) |
                    models.Q(event_type__in=['GRADE_REVIEW_REQUESTED', 'GRADE_REVIEW_RESOLVED'], announcement_version__isnull=True, activity__isnull=True, quiz_version__isnull=True, quiz_attempt__isnull=True, grade_record__isnull=True, revision_request__isnull=True, grade_review__isnull=False)
                ),
                name="valid_notification_event_source",
            )
        ]

    def __str__(self):
        return self.title


# ==========================================
# INDIVIDUAL NOTIFICATION
# ==========================================

class Notification(models.Model):

    event = models.ForeignKey(
        NotificationEvent,
        on_delete=models.PROTECT,
        related_name="notifications",
    )

    recipient = models.ForeignKey(
        "schools.SchoolMembership",
        on_delete=models.PROTECT,
        related_name="notifications",
    )

    recipient_role = models.CharField(max_length=20, choices=[("STUDENT", "Student"), ("TEACHER", "Teacher"), ("PARENT", "Parent")], default="STUDENT")

    is_read = models.BooleanField(
        default=False,
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at", "-pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["event", "recipient", "recipient_role"],
                name="unique_event_recipient_role",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        is_read=False,
                        read_at__isnull=True,
                    )
                    |
                    models.Q(
                        is_read=True,
                        read_at__isnull=False,
                    )
                ),
                name="valid_notification_read_state",
            ),
        ]

        indexes = [
            models.Index(
                fields=["recipient", "is_read"],
            ),
        ]

    def __str__(self):
        return self.event.title

class PersonalCalendarEvent(models.Model):
    # Private-only provisional model; school is derived from owner membership.
    owner = models.ForeignKey(SchoolMembership, on_delete=models.PROTECT,
                              related_name="personal_calendar_events")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["owner", "starts_at"])]
        constraints = [models.CheckConstraint(
            condition=models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=models.F("starts_at")),
            name="valid_personal_calendar_interval")]



# ==========================================
# SCHOOL ADMIN NOTIFICATIONS
# ==========================================

class SchoolAdminNotification(models.Model):

    recipient = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="school_admin_notifications",
    )

    title = models.CharField(max_length=255)

    message = models.TextField()

    category = models.CharField(max_length=40)

    related_type = models.CharField(
        max_length=60,
        blank=True,
        default="",
    )

    related_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    idempotency_key = models.CharField(
        max_length=255,
        unique=True,
    )

    is_read = models.BooleanField(default=False)

    read_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

        indexes = [
            models.Index(
                fields=["recipient", "is_read"],
                name="sa_notif_rec_read_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        is_read=False,
                        read_at__isnull=True,
                    )
                    |
                    models.Q(
                        is_read=True,
                        read_at__isnull=False,
                    )
                ),
                name="sa_notif_read_state_valid",
            ),
        ]

    def __str__(self):
        return self.title

class SchoolBulletin(models.Model):
    include_guardians = models.BooleanField(default=False)
    school = models.ForeignKey("schools.School", on_delete=models.PROTECT)
    author = models.ForeignKey("schools.SchoolMembership", on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    content = models.TextField()
    published_at = models.DateTimeField(auto_now_add=True)
    read_by = models.ManyToManyField("schools.SchoolMembership", related_name="read_school_bulletins", blank=True)
