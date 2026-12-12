from django.db import models

from schools.models import SchoolMembership

from academics.models import (
    SubjectOffering,
    StudentEnrollment,
)


# ==========================================
# ACTIVITY
# ==========================================

class Activity(models.Model):

    author = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="created_activities",
    )

    subject_offering = models.ForeignKey(
        SubjectOffering,
        on_delete=models.PROTECT,
        related_name="activities",
    )

    title = models.CharField(max_length=255)

    instructions = models.TextField()

    due_at = models.DateTimeField()

    max_score = models.PositiveIntegerField(default=100)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_at", "pk"]

    def __str__(self):
        return self.title


# ==========================================
# ACTIVITY SUBMISSION
# ==========================================

class ActivitySubmission(models.Model):

    activity = models.ForeignKey(
        Activity,
        on_delete=models.PROTECT,
        related_name="submissions",
    )

    enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.PROTECT,
        related_name="activity_submissions",
    )

    answer = models.TextField()

    is_late = models.BooleanField(default=False)

    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["activity", "enrollment"],
                name="unique_activity_student_submission",
            )
        ]

    def __str__(self):
        return f"{self.activity.title} - {self.enrollment}"


# ==========================================
# ACTIVITY GRADE
# ==========================================

class ActivityGrade(models.Model):

    submission = models.OneToOneField(
        ActivitySubmission,
        on_delete=models.PROTECT,
        related_name="grade",
    )

    enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.PROTECT,
        related_name="activity_grades",
    )

    graded_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="given_activity_grades",
    )

    score = models.PositiveIntegerField()

    feedback = models.TextField(blank=True, default="")

    graded_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.submission.activity.title}: {self.score}"


# ==========================================
# QUIZ
# ==========================================

class Quiz(models.Model):

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    author = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="created_quizzes",
    )

    subject_offering = models.ForeignKey(
        SubjectOffering,
        on_delete=models.PROTECT,
        related_name="quizzes",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )


# ==========================================
# QUIZ VERSION
# ==========================================

class QuizVersion(models.Model):

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.PROTECT,
        related_name="versions",
    )

    version_number = models.PositiveIntegerField(
        default=1,
    )

    title = models.CharField(max_length=255)

    instructions = models.TextField(
        blank=True,
        default="",
    )

    available_from = models.DateTimeField()

    available_until = models.DateTimeField()

    duration_minutes = models.PositiveIntegerField()

    max_attempts = models.PositiveIntegerField(
        default=1,
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "version_number"],
                name="unique_quiz_version",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    available_until__gt=models.F(
                        "available_from"
                    )
                ),
                name="valid_quiz_availability",
            ),
            models.CheckConstraint(
                condition=models.Q(duration_minutes__gte=1),
                name="valid_quiz_duration",
            ),
            models.CheckConstraint(
                condition=models.Q(max_attempts__gte=1),
                name="valid_quiz_attempt_limit",
            ),
        ]


# ==========================================
# QUIZ QUESTION
# ==========================================

class QuizQuestion(models.Model):

    class QuestionType(models.TextChoices):

        MULTIPLE_CHOICE = (
            "MULTIPLE_CHOICE",
            "Multiple Choice",
        )

        TRUE_FALSE = (
            "TRUE_FALSE",
            "True or False",
        )

        MULTIPLE_SELECT = (
            "MULTIPLE_SELECT",
            "Multiple Select",
        )

        SHORT_ANSWER = (
            "SHORT_ANSWER",
            "Short Answer",
        )

    version = models.ForeignKey(
        QuizVersion,
        on_delete=models.PROTECT,
        related_name="questions",
    )

    question_text = models.TextField()

    question_type = models.CharField(
        max_length=30,
        choices=QuestionType.choices,
    )

    points = models.PositiveIntegerField(
        default=1,
    )

    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position", "pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["version", "position"],
                name="unique_quiz_question_position",
            ),
            models.CheckConstraint(
                condition=models.Q(points__gte=1),
                name="positive_quiz_question_points",
            ),
        ]


# ==========================================
# QUIZ QUESTION OPTION
# ==========================================

class QuizQuestionOption(models.Model):

    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.PROTECT,
        related_name="options",
    )

    option_text = models.CharField(
        max_length=1000,
    )

    is_correct = models.BooleanField(
        default=False,
    )

    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position", "pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["question", "position"],
                name="unique_quiz_option_position",
            ),
        ]


# ==========================================
# QUIZ ATTEMPT
# ==========================================

class QuizAttempt(models.Model):

    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUBMITTED = "SUBMITTED", "Submitted"
        EXPIRED = "EXPIRED", "Expired"

    version = models.ForeignKey(
        QuizVersion,
        on_delete=models.PROTECT,
        related_name="attempts",
    )

    enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.PROTECT,
        related_name="quiz_attempts",
    )

    attempt_number = models.PositiveIntegerField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )

    started_at = models.DateTimeField()

    expires_at = models.DateTimeField()

    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    score = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    max_score = models.PositiveIntegerField()

    # Grade release timestamp
    grade_released_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Teacher feedback
    feedback = models.TextField(
        blank=True,
        default="",
    )

    # Feedback release timestamp
    feedback_released_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "version",
                    "enrollment",
                    "attempt_number",
                ],
                name="unique_quiz_attempt_number",
            ),
        ]


# ==========================================
# QUIZ ANSWER
# ==========================================

class QuizAnswer(models.Model):

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.PROTECT,
        related_name="answers",
    )

    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.PROTECT,
        related_name="answers",
    )

    answer_value = models.TextField(
        blank=True,
        default="",
    )

    awarded_points = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    saved_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_quiz_attempt_answer",
            ),
        ]


# ==========================================
# QUIZ ANSWER OPTION
# ==========================================

class QuizAnswerOption(models.Model):

    answer = models.ForeignKey(
        QuizAnswer,
        on_delete=models.PROTECT,
        related_name="selected_options",
    )

    option = models.ForeignKey(
        QuizQuestionOption,
        on_delete=models.PROTECT,
        related_name="selected_answers",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["answer", "option"],
                name="unique_quiz_selected_option",
            ),
        ]

    
# ==========================================
# STUDENT PERSONAL TASK CHECKLIST
# ==========================================

class StudentTaskChecklist(models.Model):

    enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.PROTECT,
        related_name="task_checklists",
    )

    activity = models.ForeignKey(
        Activity,
        on_delete=models.PROTECT,
        related_name="student_checklists",
    )

    is_checked = models.BooleanField(
        default=False,
    )

    checked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        constraints = [

            models.UniqueConstraint(
                fields=["enrollment", "activity"],
                name="unique_student_activity_checklist",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        is_checked=True,
                        checked_at__isnull=False,
                    )
                    |
                    models.Q(
                        is_checked=False,
                        checked_at__isnull=True,
                    )
                ),
                name="valid_student_checklist_state",
            ),

        ]

    def __str__(self):

        return (
            f"{self.enrollment_id} - "
            f"{self.activity.title}"
        )

    
# ==========================================
# ACTIVITY VERSION
# ==========================================

class ActivityVersion(models.Model):

    class Category(models.TextChoices):

        ASSIGNMENT = "ASSIGNMENT", "Assignment"

        WRITTEN_ACTIVITY = (
            "WRITTEN_ACTIVITY",
            "Written Activity",
        )

        PROJECT = "PROJECT", "Project"

        PERFORMANCE_TASK = (
            "PERFORMANCE_TASK",
            "Performance Task",
        )

        OTHER = "OTHER", "Other"

    activity = models.ForeignKey(
        Activity,
        on_delete=models.PROTECT,
        related_name="versions",
    )

    version_number = models.PositiveIntegerField(
        default=1,
    )

    title = models.CharField(
        max_length=255,
    )

    instructions = models.TextField()

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        default=Category.OTHER,
    )

    due_at = models.DateTimeField()

    max_score = models.PositiveIntegerField(
        default=100,
    )

    allow_file = models.BooleanField(
        default=False,
    )

    allow_link = models.BooleanField(
        default=False,
    )

    # Compatibility marker for existing activities.
    # New activities must use FILE or LINK.

    is_legacy = models.BooleanField(
        default=False,
    )

    submission_requirements = models.TextField(
        blank=True,
        default="",
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-version_number"]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "activity",
                    "version_number",
                ],
                name="unique_activity_version_number",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    version_number__gte=1,
                ),
                name="positive_activity_version_number",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    max_score__gte=1,
                ),
                name="positive_activity_version_score",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(is_legacy=True)
                    |
                    models.Q(allow_file=True)
                    |
                    models.Q(allow_link=True)
                ),
                name="valid_activity_submission_method",
            ),

        ]

    def __str__(self):

        return (
            f"{self.title} - "
            f"Version {self.version_number}"
        )

    
# ==========================================
# SUBMISSION VERSION
# ==========================================

class SubmissionVersion(models.Model):

    class Method(models.TextChoices):

        FILE = "FILE", "File Upload"

        LINK = "LINK", "External Link"

        LEGACY_TEXT = (
            "LEGACY_TEXT",
            "Legacy Text Submission",
        )

    submission = models.ForeignKey(
        ActivitySubmission,
        on_delete=models.PROTECT,
        related_name="versions",
    )

    activity_version = models.ForeignKey(
        ActivityVersion,
        on_delete=models.PROTECT,
        related_name="submission_versions",
    )

    version_number = models.PositiveIntegerField(
        default=1,
    )

    method = models.CharField(
        max_length=20,
        choices=Method.choices,
    )

    external_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    legacy_answer = models.TextField(
        blank=True,
        default="",
    )

    submitted_at = models.DateTimeField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-version_number"]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "submission",
                    "version_number",
                ],
                name="unique_submission_version_number",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    version_number__gte=1,
                ),
                name="positive_submission_version_number",
            ),

            models.CheckConstraint(
                condition=(

                    (
                        models.Q(method="FILE")
                        &
                        models.Q(external_url="")
                        &
                        models.Q(legacy_answer="")
                    )

                    |

                    (
                        models.Q(method="LINK")
                        &
                        ~models.Q(external_url="")
                        &
                        models.Q(legacy_answer="")
                    )

                    |

                    (
                        models.Q(method="LEGACY_TEXT")
                        &
                        models.Q(external_url="")
                        &
                        ~models.Q(legacy_answer="")
                    )

                ),
                name="valid_submission_version_content",
            ),

        ]

    def __str__(self):

        return (
            f"Submission {self.submission_id} - "
            f"Version {self.version_number}"
        )

    
# ==========================================
# SUBMISSION ATTACHMENT
# ==========================================

class SubmissionAttachment(models.Model):

    submission_version = models.ForeignKey(
        SubmissionVersion,
        on_delete=models.PROTECT,
        related_name="attachments",
    )

    original_filename = models.CharField(
        max_length=255,
    )

    storage_key = models.CharField(
        max_length=500,
        unique=True,
    )

    content_type = models.CharField(
        max_length=150,
    )

    size_bytes = models.PositiveBigIntegerField()

    sha256 = models.CharField(
        max_length=64,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        constraints = [

            models.CheckConstraint(
                condition=models.Q(
                    size_bytes__gt=0,
                ),
                name="positive_attachment_size",
            ),

        ]

    def __str__(self):

        return self.original_filename
     
    
# ==========================================
# SUBMISSION REVISION REQUEST
# ==========================================

class RevisionRequest(models.Model):

    submission = models.ForeignKey(
        ActivitySubmission,
        on_delete=models.PROTECT,
        related_name="revision_requests",
    )

    reviewed_version = models.ForeignKey(
        SubmissionVersion,
        on_delete=models.PROTECT,
        related_name="received_revision_requests",
    )

    requested_by = models.ForeignKey(
        SchoolMembership,
        on_delete=models.PROTECT,
        related_name="requested_submission_revisions",
    )

    instructions = models.TextField()

    due_at = models.DateTimeField()

    response_version = models.OneToOneField(
        SubmissionVersion,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="answered_revision_request",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [

            models.UniqueConstraint(
                fields=["submission"],
                condition=models.Q(
                    response_version__isnull=True,
                ),
                name="unique_unanswered_revision_request",
            ),

        ]

    def __str__(self):

        return (
            f"Revision request "
            f"#{self.pk}"
        )

# Provisional S3.5A grade foundation. Existing grade APIs remain unchanged.
class GradeRecord(models.Model):
    enrollment = models.ForeignKey(StudentEnrollment, on_delete=models.PROTECT, related_name="grade_records")
    activity_submission = models.OneToOneField(ActivitySubmission, on_delete=models.PROTECT, null=True, blank=True, related_name="canonical_grade")
    quiz_attempt = models.OneToOneField(QuizAttempt, on_delete=models.PROTECT, null=True, blank=True, related_name="canonical_grade")
    graded_by = models.ForeignKey(SchoolMembership, on_delete=models.PROTECT, null=True, blank=True, related_name="canonical_grades_given")
    score = models.PositiveIntegerField()
    max_score = models.PositiveIntegerField()
    feedback = models.TextField(blank=True, default="")
    grade_released_at = models.DateTimeField(null=True, blank=True)
    feedback_released_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(models.Q(activity_submission__isnull=False, quiz_attempt__isnull=True) | models.Q(activity_submission__isnull=True, quiz_attempt__isnull=False)), name="grade_exactly_one_source"),
            models.CheckConstraint(condition=models.Q(max_score__gt=0, score__lte=models.F("max_score")), name="grade_valid_score_range"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if bool(self.activity_submission_id) == bool(self.quiz_attempt_id):
            raise ValidationError("Exactly one assessment source is required.")
        source = self.activity_submission if self.activity_submission_id else self.quiz_attempt
        assessment = source.activity if self.activity_submission_id else source.version.quiz
        if source.enrollment_id != self.enrollment_id:
            raise ValidationError("Grade enrollment must match source enrollment.")
        if self.enrollment.subject_offering_id != assessment.subject_offering_id:
            raise ValidationError("Grade offering must match source offering.")
        if self.enrollment.section_enrollment.membership.school_id != assessment.author.school_id:
            raise ValidationError("Grade school must match source school.")
        if self.graded_by_id and self.graded_by.school_id != assessment.author.school_id:
            raise ValidationError("Grader school must match source school.")
        if self.quiz_attempt_id and source.status != QuizAttempt.Status.SUBMITTED:
            raise ValidationError("Quiz must be submitted before grading.")


class GradeRecordHistory(models.Model):
    grade_record = models.ForeignKey(GradeRecord, on_delete=models.PROTECT, related_name="history")
    changed_by = models.ForeignKey(SchoolMembership, on_delete=models.PROTECT, null=True, blank=True, related_name="grade_history_changes")
    previous_state = models.JSONField(default=dict)
    new_state = models.JSONField(default=dict)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class GradeReviewRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        RESOLVED = 'RESOLVED', 'Resolved'

    grade_record = models.ForeignKey(GradeRecord, on_delete=models.PROTECT, related_name='review_requests')
    requested_by = models.ForeignKey(SchoolMembership, on_delete=models.PROTECT, related_name='requested_grade_reviews')
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    response = models.TextField(blank=True, default='')
    reviewed_by = models.ForeignKey(SchoolMembership, on_delete=models.PROTECT, null=True, blank=True, related_name='resolved_grade_reviews')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        constraints = [
            models.UniqueConstraint(fields=['grade_record'], condition=models.Q(status='PENDING'), name='one_pending_grade_review'),
            models.CheckConstraint(condition=(models.Q(status='PENDING', reviewed_by__isnull=True, reviewed_at__isnull=True, response='') | (models.Q(status='RESOLVED', reviewed_by__isnull=False, reviewed_at__isnull=False) & ~models.Q(response=''))), name='valid_grade_review_state'),
        ]
