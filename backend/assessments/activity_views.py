from .grade_service import sync_activity_grade, activity_visibility
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from communications.notification_service import (
    notify_activity,
)
from django.views.decorators.http import (
    require_http_methods,
    require_GET,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import SchoolRoleAssignment

from academics.views import valid_id

from academics.enrollment_views import (
    get_role_membership,
    active_student_enrollments,
)

from communications.announcement_service import (
    teacher_offerings,
)

from .models import (
    Activity,
    ActivitySubmission,
    ActivityGrade,
    ActivityVersion,
    SubmissionVersion,
    SubmissionAttachment,
)

from .activity_service import (
    teacher_activities,
    student_activities,
    serialize_activity as serialize_legacy_activity,
    serialize_submission as serialize_legacy_submission,
)


from .submission_storage import (SubmissionError, private_uploads_available, validate_files, validate_link, store_file, cleanup_files)


def serialize_submission(submission):
    item = serialize_legacy_submission(submission)
    version = submission.versions.first()
    item["version"] = None if version is None else {
        "id": version.pk, "activity_version_id": version.activity_version_id,
        "version_number": version.version_number, "method": version.method,
        "external_url": version.external_url,
        "attachments": list(version.attachments.values("id", "original_filename", "content_type", "size_bytes")),
    }
    return item



def _apply_activity_version(item, version, now, publication_status):

    item.update({
        "title": version.title,
        "instructions": version.instructions,
        "due_at": version.due_at.isoformat(),
        "max_score": version.max_score,
        "is_overdue": now > version.due_at,
        "activity_version_id": version.pk,
        "version_number": version.version_number,
        "category": version.category,
        "allow_file": version.allow_file,
        "allow_link": version.allow_link,
        "submission_requirements": version.submission_requirements,
        "is_legacy": version.is_legacy,
        "publication_status": publication_status,
        "published_at": (
            version.published_at.isoformat()
            if version.published_at else None
        ),
    })

    return item


def serialize_activity(activity):
    """Serialize the latest published version for student visibility."""

    now = timezone.now()

    item = serialize_legacy_activity(activity)

    version = activity.versions.filter(
        published_at__lte=now,
    ).order_by(
        "-version_number",
        "-pk",
    ).first()

    if version is None:

        item.update({
            "activity_version_id": None,
            "version_number": None,
            "category": None,
            "allow_file": False,
            "allow_link": False,
            "submission_requirements": "",
            "is_legacy": None,
            "publication_status": (
                "UNPUBLISHED"
                if activity.versions.exists()
                else "LEGACY"
            ),
            "published_at": None,
        })

        return item

    return _apply_activity_version(
        item,
        version,
        now,
        "PUBLISHED",
    )


def serialize_teacher_activity(activity):
    """Teachers can see their latest draft or published version."""

    now = timezone.now()

    item = serialize_legacy_activity(activity)

    version = activity.versions.order_by(
        "-version_number",
        "-pk",
    ).first()

    if version is None:
        item.update({
            "activity_version_id": None,
            "version_number": None,
            "publication_status": "LEGACY",
            "published_at": None,
        })
        return item

    status = (
        "PUBLISHED"
        if version.published_at is not None
        and version.published_at <= now
        else "DRAFT"
    )

    return _apply_activity_version(
        item,
        version,
        now,
        status,
    )
# ==========================================
# TEACHER - CREATE AND LIST ACTIVITIES
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect

def teacher_activity_list(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if request.method == "GET":

        activities = teacher_activities(membership)

        return JsonResponse({
            "activities": [
                serialize_teacher_activity(activity)
                for activity in activities
            ]
        })

    data = read_json(request)

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    # Preserve the existing API behavior:
    # requests without an action publish immediately.
    action = data.get("action", "PUBLISH")

    if not isinstance(action, str) or action not in ("DRAFT", "PUBLISH"):
        return JsonResponse(
            {"error": "Action must be DRAFT or PUBLISH."},
            status=400,
        )

    title = data.get("title")
    instructions = data.get("instructions")
    offering_id = data.get("subject_offering_id")
    due_at = data.get("due_at")
    max_score = data.get("max_score", 100)
    category = data.get("category")
    allow_file = data.get("allow_file", False)
    allow_link = data.get("allow_link", False)
    requirements = data.get("submission_requirements", "")

    if category not in ActivityVersion.Category.values:
        return JsonResponse({"error": "Invalid activity category."}, status=400)

    if (
        type(allow_file) is not bool
        or type(allow_link) is not bool
        or not (allow_file or allow_link)
    ):
        return JsonResponse(
            {"error": "Enable FILE or LINK submission."},
            status=400,
        )

    if allow_file and not private_uploads_available():
        return JsonResponse({"error": "Private storage is unavailable. Select link submission."}, status=503)

    if not isinstance(requirements, str) or len(requirements) > 20000:
        return JsonResponse({"error": "Invalid submission requirements."}, status=400)

    if (
        not isinstance(title, str)
        or not title.strip()
        or len(title.strip()) > 255
    ):
        return JsonResponse(
            {"error": "Valid activity title is required."},
            status=400,
        )

    if (
        not isinstance(instructions, str)
        or not instructions.strip()
        or len(instructions) > 20000
    ):
        return JsonResponse(
            {"error": "Valid instructions are required."},
            status=400,
        )

    if not valid_id(offering_id):
        return JsonResponse(
            {"error": "Invalid subject offering ID."},
            status=400,
        )

    if type(max_score) is not int or not 1 <= max_score <= 10000:
        return JsonResponse(
            {"error": "Maximum score must be between 1 and 10000."},
            status=400,
        )

    try:
        deadline = (
            parse_datetime(due_at)
            if isinstance(due_at, str)
            else None
        )
    except (ValueError, OverflowError):
        deadline = None

    if deadline is None or timezone.is_naive(deadline):
        return JsonResponse(
            {"error": "Deadline must include a valid timezone."},
            status=400,
        )

    if deadline <= timezone.now():
        return JsonResponse(
            {"error": "Deadline must be in the future."},
            status=400,
        )

    if not teacher_offerings(membership).filter(
        subject_offering_id=offering_id
    ).exists():

        return JsonResponse(
            {"error": "You are not assigned to this class."},
            status=403,
        )

    with transaction.atomic():

        activity = Activity.objects.create(
            author=membership,
            subject_offering_id=offering_id,
            title=title.strip(),
            instructions=instructions.strip(),
            due_at=deadline,
            max_score=max_score,
        )

        version = ActivityVersion.objects.create(
            activity=activity,
            version_number=1,
            title=activity.title,
            instructions=activity.instructions,
            category=category,
            due_at=activity.due_at,
            max_score=activity.max_score,
            allow_file=allow_file,
            allow_link=allow_link,
            submission_requirements=requirements.strip(),
            published_at=(
                timezone.now()
                if action == "PUBLISH"
                else None
            ),
        )

        if action == "PUBLISH":
            notify_activity(activity, version)

    return JsonResponse({
        "message": (
            "Activity published successfully."
            if action == "PUBLISH"
            else "Activity saved as draft."
        ),
        "activity": serialize_teacher_activity(activity),
    }, status=201)


@require_POST
@csrf_protect
def publish_teacher_activity(request, activity_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(activity_id):
        return JsonResponse(
            {"error": "Invalid activity ID."},
            status=400,
        )

    with transaction.atomic():

        activity = Activity.objects.select_for_update().filter(
            pk=activity_id,
            author=membership,
            subject_offering_id__in=teacher_offerings(membership),
            is_active=True,
        ).first()

        if activity is None:
            return JsonResponse(
                {"error": "Activity not found."},
                status=404,
            )

        version = ActivityVersion.objects.select_for_update().filter(
            activity=activity,
        ).order_by(
            "-version_number",
            "-pk",
        ).first()

        if version is None:
            return JsonResponse(
                {"error": "Activity version not found."},
                status=404,
            )

        if version.published_at is not None:
            return JsonResponse(
                {"error": "Activity version is already published."},
                status=409,
            )

        if version.due_at <= timezone.now():
            return JsonResponse(
                {"error": "Activity deadline has already passed."},
                status=400,
            )

        version.published_at = timezone.now()

        version.save(
            update_fields=["published_at"]
        )

        notify_activity(activity, version)

    return JsonResponse({
        "message": "Activity published successfully.",
        "activity": serialize_teacher_activity(activity),
    })
# ==========================================
# STUDENT - VIEW ACTIVITIES
# ==========================================

@require_GET
def student_activity_list(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    activities, enrollments = student_activities(
        membership
    )

    submissions = ActivitySubmission.objects.filter(
        enrollment__in=enrollments,
        activity__in=activities,
        enrollment__subject_offering_id=F(
            "activity__subject_offering_id"
        ),
    ).select_related(
        "grade",
        "enrollment__section_enrollment__membership__user",
    )

    submission_map = {
        submission.activity_id: submission
        for submission in submissions
    }

    results = []

    for activity in activities:

        item = serialize_activity(activity)

        submission = submission_map.get(activity.pk)

        if submission:

            item["submission"] = serialize_submission(
                submission
            )

            item["submission"].update(activity_visibility(submission))
            item["status"] = item["submission"]["status"]

        else:

            item["submission"] = None

            item["status"] = (
                "OVERDUE"
                if item["is_overdue"]
                else "PENDING"
            )

        results.append(item)

    return JsonResponse({
        "total_activities": len(results),
        "activities": results,
    })


# ==========================================
# STUDENT - SUBMIT ACTIVITY
# ==========================================

@require_POST
@csrf_protect
def submit_activity(request, activity_id):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error
    if not valid_id(activity_id):
        return JsonResponse({"error": "Invalid activity ID."}, status=400)
    multipart = request.content_type == "multipart/form-data"
    data = request.POST if multipart else read_json(request)
    if data is None or (not multipart and not isinstance(data, dict)):
        return JsonResponse({"error": "Invalid request."}, status=400)
    method = data.get("method", "LEGACY_TEXT")
    version_id = data.get("activity_version_id")
    if multipart:
        try:
            version_id = int(version_id)
        except (TypeError, ValueError):
            version_id = None
    files = request.FILES.getlist("files") if multipart else []
    url = data.get("external_url", "")
    answer = data.get("answer", "")
    stored = []
    try:
        with transaction.atomic():
            activities, enrollments = student_activities(membership)
            activity = activities.filter(pk=activity_id).select_for_update(of=("self",)).first()
            if activity is None:
                raise SubmissionError("Activity not found.", 404)
            version = activity.versions.filter(published_at__lte=timezone.now()).first()
            if version is None:
                raise SubmissionError("Activity version unavailable.", 409)
            if not (version.is_legacy and version_id is None and method == "LEGACY_TEXT"):
                if not valid_id(version_id) or version_id != version.pk:
                    raise SubmissionError("Refresh the activity and submit its current version.", 409)
            matches = list(enrollments.filter(subject_offering_id=activity.subject_offering_id)[:2])
            if len(matches) != 1:
                raise SubmissionError("Enrollment unavailable or ambiguous.", 409)
            enrollment = matches[0]
            if ActivitySubmission.objects.filter(activity=activity, enrollment=enrollment).exists():
                raise SubmissionError("Already submitted.", 409)
            if timezone.now() >= version.due_at:
                raise SubmissionError("The initial submission deadline has passed.", 409)
            if method == "FILE" and version.allow_file and multipart and not url and not answer:
                validate_files(files)
                for upload in files:
                    stored.append(store_file(upload))
            elif method == "LINK" and version.allow_link and not multipart and not files and not answer:
                url = validate_link(url)
            elif method == "LEGACY_TEXT" and version.is_legacy and not multipart and not url and not files:
                if not isinstance(answer, str) or not answer.strip() or len(answer) > 50000:
                    raise SubmissionError("Invalid legacy answer.")
                answer = answer.strip()
            else:
                raise SubmissionError("Submission method or content not allowed.")
            if timezone.now() >= version.due_at:
                raise SubmissionError("The initial submission deadline has passed.", 409)
            submission = ActivitySubmission.objects.create(activity=activity, enrollment=enrollment,
                answer=answer if method == "LEGACY_TEXT" else "", is_late=False)
            sv = SubmissionVersion.objects.create(submission=submission, activity_version=version,
                version_number=1, method=method, external_url=url if method == "LINK" else "",
                legacy_answer=answer if method == "LEGACY_TEXT" else "", submitted_at=submission.submitted_at)
            for metadata in stored:
                SubmissionAttachment.objects.create(submission_version=sv, **metadata)
            receipt = serialize_submission(submission)
    except SubmissionError as exc:
        cleanup_files(stored)
        return JsonResponse({"error": str(exc)}, status=exc.status)
    except Exception:
        cleanup_files(stored)
        raise
    return JsonResponse({"message": "Activity submitted successfully.", "submission": receipt}, status=201)


# ==========================================
# TEACHER - VIEW STUDENT SUBMISSIONS
# ==========================================

@require_GET
def teacher_activity_submissions(request, activity_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(activity_id):
        return JsonResponse(
            {"error": "Invalid activity ID."},
            status=400,
        )

    activity = teacher_activities(membership).filter(
        pk=activity_id,
    ).first()

    if activity is None:
        return JsonResponse(
            {"error": "Activity not found."},
            status=404,
        )

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        subject_offering_id=activity.subject_offering_id,
    ).select_related(
        "section_enrollment__membership__user",
    )

    submissions = ActivitySubmission.objects.filter(
        activity=activity,
        enrollment__in=enrollments,
    ).select_related(
        "grade",
        "enrollment__section_enrollment__membership__user",
    )

    submission_map = {
        submission.enrollment_id: submission
        for submission in submissions
    }

    students = []

    for enrollment in enrollments:

        user = enrollment.section_enrollment.membership.user

        submission = submission_map.get(enrollment.pk)

        students.append({
            "enrollment_id": enrollment.pk,
            "student_name": user.get_full_name(),
            "status": (
                "GRADED"
                if submission and hasattr(submission, "grade")
                else "SUBMITTED"
                if submission
                else "OVERDUE"
                if timezone.now() > activity.due_at
                else "PENDING"
            ),
            "submission": (
                serialize_submission(submission)
                if submission
                else None
            ),
        })

    submitted_count = len(submission_map)

    return JsonResponse({
        "activity": serialize_activity(activity),
        "total_students": len(students),
        "submitted_count": submitted_count,
        "missing_count": len(students) - submitted_count,
        "students": students,
    })


# ==========================================
# TEACHER - GRADE STUDENT SUBMISSION
# ==========================================

@require_POST
@csrf_protect
def grade_submission(request, submission_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(submission_id):
        return JsonResponse(
            {"error": "Invalid submission ID."},
            status=400,
        )

    data = read_json(request)

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    score = data.get("score")
    feedback = data.get("feedback", "")

    if type(score) is not int or score < 0:
        return JsonResponse(
            {"error": "Valid score is required."},
            status=400,
        )

    if not isinstance(feedback, str) or len(feedback) > 10000:
        return JsonResponse(
            {"error": "Invalid feedback."},
            status=400,
        )

    allowed_activities = teacher_activities(membership)

    enrollments = active_student_enrollments(
        membership.school_id
    )

    submission = ActivitySubmission.objects.filter(
        pk=submission_id,
        activity__in=allowed_activities,
        enrollment__in=enrollments,
        enrollment__subject_offering_id=F(
            "activity__subject_offering_id"
        ),
    ).select_related(
        "activity",
        "enrollment",
    ).first()

    if submission is None:
        return JsonResponse(
            {"error": "Submission not found."},
            status=404,
        )

    version = submission.versions.first()
    maximum = version.activity_version.max_score if version else submission.activity.max_score
    if score > maximum:
        return JsonResponse(
            {"error": "Score exceeds maximum activity score."},
            status=400,
        )

    with transaction.atomic():

        submission = ActivitySubmission.objects.select_for_update().get(pk=submission.pk)
        version = submission.versions.first()
        maximum = version.activity_version.max_score if version else submission.activity.max_score
        if score > maximum:
            return JsonResponse({"error": "Score exceeds maximum."}, status=400)
        grade, created = ActivityGrade.objects.get_or_create(
            submission=submission,
            defaults={
                "enrollment": submission.enrollment,
                "graded_by": membership,
                "score": score,
                "feedback": feedback.strip(),
            },
        )

        if created:
            sync_activity_grade(grade)

    if not created:
        return JsonResponse(
            {"error": "Submission has already been graded."},
            status=409,
        )

    return JsonResponse({
        "message": "Submission graded successfully.",
        "grade": {
            "id": grade.pk,
            "submission_id": submission.pk,
            "enrollment_id": grade.enrollment_id,
            "score": grade.score,
            "max_score": maximum,
            "feedback": grade.feedback,
        },
    }, status=201)