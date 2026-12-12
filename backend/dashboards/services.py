from django.db.models import F
from django.utils import timezone

from academics.models import SubjectOffering

from academics.enrollment_views import (
    active_student_enrollments,
)

from communications.models import AnnouncementRead

from communications.announcement_service import (
    latest_versions,
    teacher_offerings,
    student_announcements,
    serialize_announcement,
)

from communications.notification_service import (
    student_notifications,
    serialize_notification,
)

from assessments.quiz_service import (
    student_quiz_versions,
    serialize_quiz,
)

from assessments.models import ActivitySubmission

from assessments.activity_service import (
    teacher_activities,
    student_activities,
    serialize_activity,
)


# ==========================================
# USER INFORMATION
# ==========================================

def serialize_dashboard_user(membership):

    user = membership.user

    return {
        "id": user.pk,
        "membership_id": membership.pk,
        "name": user.get_full_name() or user.email,
        "email": user.email,
        "school_id": membership.school_id,
        "school_name": membership.school.name,
    }


# ==========================================
# TEACHER DASHBOARD SERVICE
# ==========================================

def get_teacher_dashboard(membership):

    now = timezone.now()

    offering_ids = teacher_offerings(membership)

    offerings = SubjectOffering.objects.filter(
        pk__in=offering_ids,
    ).select_related(
        "subject",
        "section__grade_level",
    )

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        subject_offering_id__in=offering_ids,
    )

    announcements = latest_versions().filter(
        announcement__author=membership,
        targets__subject_offering_id__in=offering_ids,
    ).select_related(
        "announcement__author__user",
    ).distinct().order_by(
        "-published_at",
        "-pk",
    )

    activities = teacher_activities(membership)

    submissions = ActivitySubmission.objects.filter(
        activity__in=activities,
        enrollment__in=enrollments,
        enrollment__subject_offering_id=F(
            "activity__subject_offering_id"
        ),
    )

    # ======================================
    # TEACHER STATISTICS
    # ======================================

    statistics = {
        "total_classes": offerings.count(),

        "total_students": enrollments.values(
            "section_enrollment__membership__user_id"
        ).distinct().count(),

        "total_announcements": announcements.count(),

        "total_activities": activities.count(),

        "upcoming_activities": activities.filter(
            due_at__gte=now,
        ).count(),

        "total_submissions": submissions.count(),

        "graded_submissions": submissions.filter(
            grade__isnull=False,
        ).count(),

        "ungraded_submissions": submissions.filter(
            grade__isnull=True,
        ).count(),
    }

    # ======================================
    # ASSIGNED CLASSES
    # ======================================

    classes = []

    for offering in offerings.order_by(
        "section__grade_level__name",
        "section__name",
        "subject__name",
    ):

        class_enrollments = enrollments.filter(
            subject_offering=offering,
        )

        classes.append({
            "subject_offering_id": offering.pk,
            "subject": offering.subject.name,
            "subject_code": offering.subject.code,
            "section": offering.section.name,
            "grade_level": (
                offering.section.grade_level.name
            ),
            "total_students": class_enrollments.values(
                "section_enrollment__membership__user_id"
            ).distinct().count(),
        })

    # ======================================
    # UPCOMING DEADLINES
    # ======================================

    upcoming_deadlines = [
        serialize_activity(activity)
        for activity in activities.filter(
            due_at__gte=now,
        ).order_by("due_at", "pk")[:5]
    ]

    # ======================================
    # RECENT ANNOUNCEMENTS
    # ======================================

    recent_announcements = [
        serialize_announcement(version)
        for version in announcements[:5]
    ]

    # ======================================
    # RECENT SUBMISSIONS
    # ======================================

    recent_submissions = []

    recent_records = submissions.select_related(
        "activity",
        "enrollment__section_enrollment__membership__user",
        "grade",
    ).order_by(
        "-submitted_at",
        "-pk",
    )[:5]

    for submission in recent_records:

        student = (
            submission.enrollment
            .section_enrollment
            .membership
            .user
        )

        grade = getattr(submission, "grade", None)

        recent_submissions.append({
            "submission_id": submission.pk,
            "activity_id": submission.activity_id,
            "activity_title": submission.activity.title,
            "student_name": (
                student.get_full_name() or student.email
            ),
            "submitted_at": (
                submission.submitted_at.isoformat()
            ),
            "is_late": submission.is_late,
            "status": (
                "GRADED" if grade else "SUBMITTED"
            ),
            "score": grade.score if grade else None,
            "max_score": submission.activity.max_score,
        })

    return {
        "role": "TEACHER",
        "user": serialize_dashboard_user(membership),
        "statistics": statistics,
        "classes": classes,
        "upcoming_deadlines": upcoming_deadlines,
        "recent_announcements": recent_announcements,
        "recent_submissions": recent_submissions,
    }


# ==========================================
# STUDENT DASHBOARD SERVICE
# ==========================================

def get_student_dashboard(membership):

    now = timezone.now()

    announcements, enrollments = student_announcements(
        membership
    )

    activities, _ = student_activities(membership)
    from django.db.models import OuterRef, Subquery
    from assessments.models import ActivityVersion, StudentTaskChecklist, RevisionRequest
    from assessments.student_grade_views import scoped_student_grades, serialize_student_grade
    latest = ActivityVersion.objects.filter(activity_id=OuterRef("pk"), published_at__lte=now).order_by("-version_number", "-pk")
    activities = activities.annotate(current_version_id=Subquery(latest.values("pk")[:1])).filter(current_version_id__isnull=False)
    versions = ActivityVersion.objects.in_bulk(activities.values_list("current_version_id", flat=True))
    grades = scoped_student_grades(membership)
    released = grades.filter(grade_released_at__lte=now)
    activity_grades = {g.activity_submission_id: g for g in released.filter(activity_submission__isnull=False)}
    checks = set(StudentTaskChecklist.objects.filter(enrollment__in=enrollments, activity__in=activities, is_checked=True, enrollment__subject_offering_id=F("activity__subject_offering_id")).values_list("activity_id", "enrollment_id"))

    # ======================================
    # ANNOUNCEMENT READ TRACKING
    # ======================================

    read_ids = set(
        AnnouncementRead.objects.filter(
            enrollment__in=enrollments,
            version__in=announcements,
            version__targets__subject_offering_id=F(
                "enrollment__subject_offering_id"
            ),
        ).values_list(
            "version_id",
            flat=True,
        )
    )

    # ======================================
    # STUDENT SUBMISSIONS
    # ======================================

    submissions = ActivitySubmission.objects.filter(
        activity__in=activities,
        enrollment__in=enrollments,
        enrollment__subject_offering_id=F(
            "activity__subject_offering_id"
        ),
    ).select_related(
        "activity",
        "grade",
    )

    submission_map = {
        (submission.activity_id, submission.enrollment_id):
            submission
        for submission in submissions
    }

    enrollment_map = {}

    for enrollment in enrollments:

        enrollment_map.setdefault(
            enrollment.subject_offering_id,
            [],
        ).append(enrollment.pk)

    pending_count = 0
    overdue_count = 0
    submitted_count = 0
    graded_count = 0

    activity_records = []

    # ======================================
    # ACTIVITY STATUS
    # ======================================

    for activity in activities.order_by(
        "due_at",
        "pk",
    ):

        eligible_enrollment_ids = enrollment_map.get(
            activity.subject_offering_id,
            [],
        )

        for enrollment_id in eligible_enrollment_ids:

            submission = submission_map.get(
                (activity.pk, enrollment_id)
            )

            grade = (
                activity_grades.get(submission.pk)
                if submission else None
            )

            if grade is not None:

                status = "GRADED"
                graded_count += 1

            elif submission is not None:

                status = "SUBMITTED"
                submitted_count += 1

            elif versions[activity.current_version_id].due_at <= now:

                status = "OVERDUE"
                overdue_count += 1

            else:

                status = "PENDING"
                pending_count += 1

            version = versions[activity.current_version_id]
            record = serialize_activity(activity)
            record.update(title=version.title, instructions=version.instructions, due_at=version.due_at.isoformat(), max_score=version.max_score, is_overdue=version.due_at <= now, activity_version_id=version.pk, is_checked=(activity.pk, enrollment_id) in checks)

            record.update({
                "enrollment_id": enrollment_id,
                "status": status,
                "submission_id": (
                    submission.pk if submission else None
                ),
                "score": grade.score if grade else None,
                "feedback": (
                    grade.feedback if grade and grade.feedback_released_at and grade.feedback_released_at <= now else None
                ),
            })

            activity_records.append(record)

    # ======================================
    # STUDENT STATISTICS
    # ======================================

    activity_records.sort(key=lambda r: (r["due_at"], r["id"], r["enrollment_id"]))
    statistics = {
        "total_subjects": enrollments.count(),

        "total_announcements": announcements.count(),

        "unread_announcements": announcements.exclude(
            pk__in=read_ids,
        ).count(),

        "total_activities": len(activity_records),

        "pending_activities": pending_count,

        "overdue_activities": overdue_count,

        "submitted_activities": submitted_count,

        "graded_activities": graded_count,

        "completed_activities": (
            submitted_count + graded_count
        ),
    }

    # ======================================
    # ENROLLED SUBJECTS
    # ======================================

    subjects = []

    subject_enrollments = enrollments.select_related(
        "subject_offering__subject",
        "subject_offering__section__grade_level",
    )

    for enrollment in subject_enrollments:

        offering = enrollment.subject_offering

        subjects.append({
            "enrollment_id": enrollment.pk,
            "subject_offering_id": offering.pk,
            "subject": offering.subject.name,
            "subject_code": offering.subject.code,
            "section": offering.section.name,
            "grade_level": (
                offering.section.grade_level.name
            ),
        })

    # ======================================
    # RECENT ANNOUNCEMENTS
    # ======================================

    recent_announcements = []

    for version in announcements[:5]:

        record = serialize_announcement(version)

        record["is_read"] = version.pk in read_ids

        recent_announcements.append(record)

    # ======================================
    # UPCOMING DEADLINES
    # ======================================

    upcoming_deadlines = [
        record
        for record in activity_records
        if record["status"] == "PENDING"
    ][:5]

    # ======================================
    # OVERDUE ACTIVITIES
    # ======================================

    overdue_activities = [
        record
        for record in activity_records
        if record["status"] == "OVERDUE"
    ][:5]

    # ======================================
    # RECENT GRADES
    # ======================================

    recent_grades = []
    for grade in released.select_related("enrollment__subject_offering__subject", "enrollment__subject_offering__section", "activity_submission__activity", "quiz_attempt__version").order_by("-grade_released_at", "-pk")[:5]:
        item = serialize_student_grade(grade, now)
        item.update(activity_id=item["assessment_id"] if item["assessment_type"] == "ACTIVITY" else None, activity_title=item["title"], graded_at=item["grade_released_at"])
        recent_grades.append(item)
    revisions = RevisionRequest.objects.filter(submission__enrollment__in=enrollments, submission__activity__in=activities, submission__activity__subject_offering_id=F("submission__enrollment__subject_offering_id"), reviewed_version__submission_id=F("submission_id"), reviewed_version__activity_version__activity_id=F("submission__activity_id"), requested_by__school_id=membership.school_id, response_version__isnull=True, due_at__gt=now).select_related("reviewed_version__activity_version").order_by("due_at", "pk")
    upcoming_revisions = [{"revision_id": r.pk, "submission_id": r.submission_id, "title": r.reviewed_version.activity_version.title, "due_at": r.due_at.isoformat()} for r in revisions[:5]]
    statistics["checked_tasks"] = sum(r["is_checked"] for r in activity_records)
    statistics["unchecked_tasks"] = len(activity_records) - statistics["checked_tasks"]
    statistics["pending_revisions"] = revisions.count()

    # ======================================
    # NOTIFICATIONS AND QUIZZES
    # ======================================

    notifications = student_notifications(membership)
    quiz_versions, _ = student_quiz_versions(membership)

    available_quizzes = quiz_versions.filter(
        available_from__lte=now,
        available_until__gt=now,
    ).order_by("available_until", "pk")

    upcoming_quizzes = quiz_versions.filter(
        available_from__gt=now,
    ).order_by("available_from", "pk")

    unread_notification_count = notifications.filter(
        is_read=False,
    ).count()

    recent_notifications = [
        serialize_notification(notification)
        for notification in notifications[:5]
    ]

    return {
        "role": "STUDENT",
        "user": serialize_dashboard_user(membership),
        "statistics": statistics,
        "subjects": subjects,
        "recent_announcements": recent_announcements,
        "upcoming_deadlines": upcoming_deadlines,
        "overdue_activities": overdue_activities,
        "recent_grades": recent_grades,
        "upcoming_revisions": upcoming_revisions,
        "unread_notification_count": unread_notification_count,
        "recent_notifications": recent_notifications,
        "total_available_quizzes": available_quizzes.count(),
        "total_upcoming_quizzes": upcoming_quizzes.count(),
        "available_quizzes": [
            serialize_quiz(version)
            for version in available_quizzes[:5]
        ],
        "upcoming_quizzes": [
            serialize_quiz(version)
            for version in upcoming_quizzes[:5]
        ],
    }