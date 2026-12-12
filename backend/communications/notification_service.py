from django.db import transaction

from academics.enrollment_views import (
    active_student_enrollments,
)

from schools.models import (
    SchoolMembership,
    SchoolRoleAssignment,
)

from .models import (
    NotificationEvent,
    Notification,
)


# ==========================================
# GET STUDENT RECIPIENTS
# ==========================================

def student_recipient_ids(school_id, offering_ids):

    enrollments = active_student_enrollments(
        school_id
    ).filter(
        subject_offering_id__in=offering_ids,
    )

    return set(
        enrollments.values_list(
            "section_enrollment__membership_id",
            flat=True,
        )
    )


# ==========================================
# CREATE NOTIFICATION EVENT
# ==========================================

@transaction.atomic
def create_notification_event(
    *,
    school_id,
    event_type,
    title,
    message,
    idempotency_key,
    recipient_ids,
    recipient_role=SchoolRoleAssignment.Role.STUDENT,
    **source,
):

    recipients = SchoolMembership.objects.filter(
        pk__in=recipient_ids,
        school_id=school_id,
        school__is_active=True,
        status=SchoolMembership.Status.ACTIVE,
        user__is_active=True,
        role_assignments__role=recipient_role,
        role_assignments__is_active=True,
    ).distinct()

    event, created = NotificationEvent.objects.get_or_create(
        idempotency_key=idempotency_key,
        defaults={
            "school_id": school_id,
            "event_type": event_type,
            "title": title[:255],
            "message": message,
            **source,
        },
    )

    if not created:
        return event

    Notification.objects.bulk_create(
        [
            Notification(
                event=event,
                recipient=recipient,
                recipient_role=recipient_role,
            )
            for recipient in recipients
        ],
        ignore_conflicts=True,
    )

    if recipient_role == SchoolRoleAssignment.Role.STUDENT:
        from .parent_notification_service import deliver_parent_receipts
        deliver_parent_receipts(event)
    return event


# ==========================================
# ANNOUNCEMENT NOTIFICATION
# ==========================================

def notify_announcement(version):

    school_id = version.announcement.author.school_id

    offering_ids = version.targets.values_list(
        "subject_offering_id",
        flat=True,
    )

    recipients = student_recipient_ids(
        school_id,
        offering_ids,
    )

    return create_notification_event(
        school_id=school_id,
        event_type=NotificationEvent.EventType.ANNOUNCEMENT,
        title="New Announcement",
        message=version.title,
        idempotency_key=f"announcement:{version.pk}",
        recipient_ids=recipients,
        announcement_version=version,
    )


# ==========================================
# ACTIVITY NOTIFICATION
# ==========================================


def notify_activity(activity, version=None):

    school_id = activity.author.school_id

    recipients = student_recipient_ids(
        school_id,
        [activity.subject_offering_id],
    )

    version_key = (
        f":version:{version.pk}"
        if version is not None
        else ""
    )

    return create_notification_event(
        school_id=school_id,
        event_type=NotificationEvent.EventType.ACTIVITY,
        title="New Activity",
        message=activity.title,
        idempotency_key=f"activity:{activity.pk}{version_key}",
        recipient_ids=recipients,
        activity=activity,
    )
# ==========================================
# QUIZ NOTIFICATION
# ==========================================

def notify_quiz(version):

    school_id = version.quiz.author.school_id

    recipients = student_recipient_ids(
        school_id,
        [version.quiz.subject_offering_id],
    )

    return create_notification_event(
        school_id=school_id,
        event_type=NotificationEvent.EventType.QUIZ,
        title="New Quiz",
        message=version.title,
        idempotency_key=f"quiz:{version.pk}",
        recipient_ids=recipients,
        quiz_version=version,
    )


# ==========================================
# GRADE AND FEEDBACK NOTIFICATIONS
# ==========================================

@transaction.atomic
def notify_quiz_release(
    attempt,
    *,
    grade=False,
    feedback=False,
):

    membership = (
        attempt.enrollment
        .section_enrollment
        .membership
    )

    school_id = attempt.version.quiz.author.school_id

    if (
        attempt.enrollment.subject_offering_id
        != attempt.version.quiz.subject_offering_id
    ):
        return

    eligible_recipients = student_recipient_ids(
        school_id,
        [attempt.version.quiz.subject_offering_id],
    )

    if membership.pk not in eligible_recipients:
        return

    if grade and attempt.grade_released_at is not None:

        create_notification_event(
            school_id=school_id,
            event_type=(
                NotificationEvent.EventType.GRADE_RELEASED
            ),
            title="Quiz Grade Released",
            message=(
                f"Your grade for "
                f"{attempt.version.title} is now available."
            ),
            idempotency_key=f"quiz-grade:{attempt.pk}:{attempt.grade_released_at.isoformat()}",
            recipient_ids=[membership.pk],
            quiz_attempt=attempt,
        )

    if feedback and attempt.feedback_released_at is not None:

        create_notification_event(
            school_id=school_id,
            event_type=(
                NotificationEvent.EventType.FEEDBACK_RELEASED
            ),
            title="Quiz Feedback Released",
            message=(
                f"Your feedback for "
                f"{attempt.version.title} is now available."
            ),
            idempotency_key=f"quiz-feedback:{attempt.pk}:{attempt.feedback_released_at.isoformat()}",
            recipient_ids=[membership.pk],
            quiz_attempt=attempt,
        )


# ==========================================
# GET STUDENT NOTIFICATIONS
# ==========================================

def student_notifications(membership):

    return Notification.objects.filter(
        recipient=membership,
        recipient_role="STUDENT",
        event__school_id=membership.school_id,
    ).exclude(event__event_type="GRADE_REVIEW_REQUESTED").select_related(
        "event",
    ).order_by(
        "-created_at",
        "-pk",
    )


# ==========================================
# SERIALIZE NOTIFICATION
# ==========================================

def serialize_notification(notification):

    event = notification.event

    return {
        "id": notification.pk,
        "event_id": event.pk,
        "event_type": event.event_type,
        "title": event.title,
        "message": event.message,
        "is_read": notification.is_read,
        "read_at": (
            notification.read_at.isoformat()
            if notification.read_at
            else None
        ),
        "created_at": (
            notification.created_at.isoformat()
        ),
        "announcement_version_id": (
            event.announcement_version_id
        ),
        "activity_id": event.activity_id,
        "grade_record_id": event.grade_record_id,
        "revision_request_id": event.revision_request_id,
        "grade_review_id": event.grade_review_id,
        "quiz_version_id": event.quiz_version_id,
        "quiz_attempt_id": event.quiz_attempt_id,
    }

# New workflows call these inside their existing atomic transactions.
def _student_event(enrollment, author, offering_id, **kwargs):
    if enrollment.subject_offering_id != offering_id:
        return
    member_id = enrollment.section_enrollment.membership_id
    if member_id not in student_recipient_ids(author.school_id, [offering_id]):
        return
    return create_notification_event(school_id=author.school_id,
                                     recipient_ids=[member_id], **kwargs)


def notify_activity_release(record, before):
    submission = record.activity_submission
    activity = submission.activity
    if record.enrollment_id != submission.enrollment_id:
        raise ValueError("Grade enrollment mismatch")
    for field, kind, title in (
        ("grade_released_at", "ACTIVITY_GRADE_RELEASED", "Activity grade released"),
        ("feedback_released_at", "ACTIVITY_FEEDBACK_RELEASED", "Activity feedback released"),
    ):
        stamp = getattr(record, field)
        if stamp is not None and not before.get(field):
            _student_event(record.enrollment, activity.author, activity.subject_offering_id,
                event_type=kind, title=title, message="Open My Grades to check availability.",
                idempotency_key=f"{kind}:{record.pk}:{stamp.isoformat()}", grade_record=record)


def notify_revision_requested(revision):
    submission = revision.submission
    activity = submission.activity
    _student_event(submission.enrollment, activity.author, activity.subject_offering_id,
        event_type="REVISION_REQUESTED", title="Revision requested",
        message="Open your submission to review the revision request.",
        idempotency_key=f"revision:{revision.pk}", revision_request=revision)


def notify_grade_review(case, resolved=False):
    record = case.grade_record
    assessment = (record.activity_submission.activity if record.activity_submission_id
                  else record.quiz_attempt.version.quiz)
    enrollment = record.enrollment
    member_id = enrollment.section_enrollment.membership_id
    if case.requested_by_id != member_id or enrollment.subject_offering_id != assessment.subject_offering_id:
        raise ValueError("Grade review scope mismatch")
    if resolved:
        _student_event(enrollment, assessment.author, assessment.subject_offering_id,
            event_type="GRADE_REVIEW_RESOLVED", title="Grade review resolved",
            message="Open your grade review to see the response.",
            idempotency_key=f"grade-review-resolved:{case.pk}", grade_review=case)
    else:
        from academics.models import TeacherAssignment
        if not TeacherAssignment.objects.filter(membership=assessment.author,
                subject_offering_id=assessment.subject_offering_id, is_active=True).exists():
            return
        create_notification_event(school_id=assessment.author.school_id,
            event_type="GRADE_REVIEW_REQUESTED", title="Grade review requested",
            message="Open your grade review queue to examine the request.",
            idempotency_key=f"grade-review-requested:{case.pk}", grade_review=case,
            recipient_ids=[assessment.author_id], recipient_role=SchoolRoleAssignment.Role.TEACHER)
