
from django.db.models import F, OuterRef, Subquery
from django.utils import timezone

from academics.enrollment_views import (
    active_student_enrollments,
)

from .models import (
    Activity,
    ActivitySubmission,
    ActivityVersion,
    StudentTaskChecklist,
)


# ==========================================
# AUTHORIZED STUDENT ACTIVITIES
# ==========================================

def student_task_enrollments(membership):

    return active_student_enrollments(
        membership.school_id
    ).filter(
        section_enrollment__membership=membership,
        section_enrollment__membership__school__is_active=True,
    )


def student_task_activities(membership):

    enrollments = student_task_enrollments(
        membership,
    )

    published = ActivityVersion.objects.filter(
        activity_id=OuterRef("pk"), published_at__lte=timezone.now(),
    ).order_by("-version_number", "-pk")

    return Activity.objects.filter(
        versions__pk=Subquery(published.values("pk")[:1]),

        subject_offering_id__in=Subquery(
            enrollments.values("subject_offering_id")
        ),

        author__school_id=membership.school_id,

        subject_offering__subject__school_id=(
            membership.school_id
        ),

        subject_offering__section__grade_level__school_id=(
            membership.school_id
        ),

        is_active=True,

    ).annotate(
        published_title=F("versions__title"),
        published_instructions=F("versions__instructions"),
        published_due_at=F("versions__due_at"),
        published_max_score=F("versions__max_score"),
    ).select_related(

        "subject_offering__subject",

        "subject_offering__section__grade_level",

    ).order_by(
        "published_due_at",
        "pk",
    )


# ==========================================
# TASK SERIALIZATION
# ==========================================

def serialize_task(
    activity,
    enrollment,
    submission=None,
    checklist=None,
    now=None,
):

    now = now or timezone.now()

    is_checked = (
        checklist.is_checked
        if checklist
        else False
    )

    deadline_passed = now >= activity.published_due_at

    if submission is not None:

        submission_status = "SUBMITTED"

    elif deadline_passed:

        submission_status = "OVERDUE"

    else:

        submission_status = "PENDING"

    return {

        "activity_id": activity.pk,

        "enrollment_id": enrollment.pk,

        "subject_offering_id": (
            activity.subject_offering_id
        ),

        "title": activity.published_title,

        "instructions": activity.published_instructions,

        "subject": (
            activity.subject_offering.subject.name
        ),

        "subject_code": (
            activity.subject_offering.subject.code
        ),

        "section": (
            activity.subject_offering.section.name
        ),

        "grade_level": (
            activity.subject_offering
            .section.grade_level.name
        ),

        "due_at": activity.published_due_at.isoformat(),

        "created_at": (
            activity.created_at.isoformat()
        ),

        "max_score": activity.published_max_score,

        "is_checked": is_checked,

        "checked_at": (
            checklist.checked_at.isoformat()
            if checklist and checklist.checked_at
            else None
        ),

        "submission_status": submission_status,

        "is_submitted": submission is not None,

        "submission_id": (
            submission.pk
            if submission
            else None
        ),

        "submitted_at": (
            submission.submitted_at.isoformat()
            if submission
            else None
        ),

        "is_late": (
            submission.is_late
            if submission
            else False
        ),

        "deadline_passed": deadline_passed,

        "seconds_remaining": max(
            0,
            int(
                (
                    activity.published_due_at - now
                ).total_seconds()
            ),
        ),

    }


# ==========================================
# BUILD STUDENT TASK LIST
# ==========================================

def get_student_tasks(membership):

    now = timezone.now()

    enrollments = list(
        student_task_enrollments(membership)
        .order_by("pk")
    )

    activities = list(
        student_task_activities(membership)
    )

    enrollment_ids = [
        enrollment.pk
        for enrollment in enrollments
    ]

    activity_ids = [
        activity.pk
        for activity in activities
    ]

    enrollments_by_offering = {}

    for enrollment in enrollments:

        enrollments_by_offering.setdefault(
            enrollment.subject_offering_id,
            [],
        ).append(enrollment)

    submissions = ActivitySubmission.objects.filter(
        enrollment_id__in=enrollment_ids,
        activity_id__in=activity_ids,
    )

    submission_map = {

        (
            submission.activity_id,
            submission.enrollment_id,
        ): submission

        for submission in submissions

    }

    checklists = StudentTaskChecklist.objects.filter(
        enrollment_id__in=enrollment_ids,
        activity_id__in=activity_ids,
    )

    checklist_map = {

        (
            checklist.activity_id,
            checklist.enrollment_id,
        ): checklist

        for checklist in checklists

    }

    tasks = []

    for activity in activities:

        matching_enrollments = (
            enrollments_by_offering.get(
                activity.subject_offering_id,
                [],
            )
        )

        for enrollment in matching_enrollments:

            key = (
                activity.pk,
                enrollment.pk,
            )

            tasks.append(

                serialize_task(

                    activity=activity,

                    enrollment=enrollment,

                    submission=submission_map.get(key),

                    checklist=checklist_map.get(key),

                    now=now,

                )

            )

    return tasks


# ==========================================
# TASK SUMMARY
# ==========================================

def summarize_tasks(tasks):

    total = len(tasks)

    checked = sum(
        task["is_checked"]
        for task in tasks
    )

    submitted = sum(
        task["is_submitted"]
        for task in tasks
    )

    overdue = sum(
        task["submission_status"] == "OVERDUE"
        for task in tasks
    )

    pending = sum(
        task["submission_status"] == "PENDING"
        for task in tasks
    )

    return {

        "total_tasks": total,

        "checked_tasks": checked,

        "unchecked_tasks": total - checked,

        "submitted_tasks": submitted,

        "pending_tasks": pending,

        "overdue_tasks": overdue,

        "checklist_progress": (
            round(checked / total * 100, 2)
            if total
            else 0
        ),

        "submission_progress": (
            round(submitted / total * 100, 2)
            if total
            else 0
        ),

    }
