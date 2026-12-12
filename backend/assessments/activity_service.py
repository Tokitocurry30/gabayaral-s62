from django.utils import timezone
from django.db.models import Exists, OuterRef, Q

from academics.enrollment_views import (
    active_student_enrollments,
)

from communications.announcement_service import (
    teacher_offerings,
)

from .models import Activity, ActivityGrade, ActivityVersion


def teacher_activities(membership):

    return Activity.objects.filter(
        author=membership,
        subject_offering_id__in=teacher_offerings(membership),
        is_active=True,
    ).select_related(
        "subject_offering__subject",
        "subject_offering__section__grade_level",
        "author__user",
    )


def student_activities(membership):

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        section_enrollment__membership=membership,
    )

    offering_ids = enrollments.values_list(
        "subject_offering_id",
        flat=True,
    )

    now = timezone.now()

    published_versions = ActivityVersion.objects.filter(
        activity_id=OuterRef("pk"),
        published_at__lte=now,
    )

    existing_versions = ActivityVersion.objects.filter(
        activity_id=OuterRef("pk"),
    )

    activities = Activity.objects.filter(
        author__school_id=membership.school_id,
        subject_offering_id__in=offering_ids,
        is_active=True,
    ).filter(
        Exists(published_versions) | ~Exists(existing_versions)
    ).select_related(
        "subject_offering__subject",
        "subject_offering__section__grade_level",
        "author__user",
    )

    return activities, enrollments


def serialize_activity(activity):

    return {
        "id": activity.pk,
        "title": activity.title,
        "instructions": activity.instructions,
        "subject_offering_id": activity.subject_offering_id,
        "subject": activity.subject_offering.subject.name,
        "section": activity.subject_offering.section.name,
        "teacher": activity.author.user.get_full_name(),
        "due_at": activity.due_at.isoformat(),
        "max_score": activity.max_score,
        "is_overdue": timezone.now() > activity.due_at,
        "created_at": activity.created_at.isoformat(),
    }


def serialize_submission(submission):

    try:
        grade = submission.grade
    except ActivityGrade.DoesNotExist:
        grade = None

    return {
        "id": submission.pk,
        "activity_id": submission.activity_id,
        "enrollment_id": submission.enrollment_id,
        "student_name": (
            submission.enrollment.section_enrollment
            .membership.user.get_full_name()
        ),
        "answer": submission.answer,
        "submitted_at": submission.submitted_at.isoformat(),
        "is_late": submission.is_late,
        "status": "GRADED" if grade else "SUBMITTED",
        "score": grade.score if grade else None,
        "feedback": grade.feedback if grade else None,
    }