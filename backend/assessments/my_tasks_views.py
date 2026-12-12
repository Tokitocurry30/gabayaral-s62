
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.csrf import csrf_protect

from django.views.decorators.http import (
    require_http_methods,
)

from accounts.views import read_json

from schools.models import SchoolRoleAssignment

from academics.enrollment_views import (
    get_role_membership,
)

from .models import (
    ActivitySubmission,
    StudentTaskChecklist,
)

from .my_tasks_service import (
    student_task_enrollments,
    student_task_activities,
    serialize_task,
    get_student_tasks,
    summarize_tasks,
)


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# STUDENT MYTASKS LIST
# ==========================================

@require_http_methods(["GET"])
def student_my_tasks(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    status = request.GET.get(
        "status",
        "ALL",
    ).strip().upper()

    allowed_statuses = {

        "ALL",

        "PENDING",

        "OVERDUE",

        "SUBMITTED",

        "CHECKED",

        "UNCHECKED",

    }

    if status not in allowed_statuses:

        return error_response(
            "Invalid task status.",
        )

    offering_id = request.GET.get(
        "subject_offering_id",
    )

    if offering_id is not None:

        try:

            offering_id = int(offering_id)

            if not 0 < offering_id <= 9223372036854775807:
                raise ValueError

        except (ValueError, TypeError):

            return error_response(
                "Invalid subject offering ID.",
            )

    all_tasks = get_student_tasks(
        membership,
    )

    tasks = all_tasks

    if offering_id is not None:

        tasks = [

            task for task in tasks

            if task["subject_offering_id"] == offering_id

        ]

    summary = summarize_tasks(tasks)

    if status == "CHECKED":

        tasks = [

            task for task in tasks

            if task["is_checked"]

        ]

    elif status == "UNCHECKED":

        tasks = [

            task for task in tasks

            if not task["is_checked"]

        ]

    elif status != "ALL":

        tasks = [

            task for task in tasks

            if task["submission_status"] == status

        ]

    return JsonResponse({

        "school_id": membership.school_id,

        "student_id": request.user.pk,

        "summary": summary,

        "total": len(tasks),

        "tasks": tasks,

    })


# ==========================================
# STUDENT ACTIVITY DETAILS
# ==========================================

@require_http_methods(["GET"])
def student_activity_detail(request, activity_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not 0 < activity_id <= 9223372036854775807:

        return error_response(
            "Invalid activity ID.",
        )

    activity = student_task_activities(
        membership,
    ).filter(
        pk=activity_id,
    ).first()

    if activity is None:

        return error_response(
            "Activity not found.",
            404,
        )

    enrollments = list(
        student_task_enrollments(
            membership,
        ).filter(
            subject_offering_id=(
                activity.subject_offering_id
            ),
        )[:2]
    )

    if len(enrollments) != 1:

        return error_response(
            "Activity enrollment could not be resolved.",
            409,
        )

    enrollment = enrollments[0]

    submission = ActivitySubmission.objects.filter(

        activity=activity,

        enrollment=enrollment,

    ).first()

    checklist = StudentTaskChecklist.objects.filter(

        activity=activity,

        enrollment=enrollment,

    ).first()

    return JsonResponse({

        "activity": serialize_task(

            activity=activity,

            enrollment=enrollment,

            submission=submission,

            checklist=checklist,

        ),

    })


# ==========================================
# UPDATE PERSONAL CHECKLIST
# ==========================================

@require_http_methods(["POST"])
@csrf_protect
def update_student_checklist(request, activity_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not 0 < activity_id <= 9223372036854775807:

        return error_response(
            "Invalid activity ID.",
        )

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response(
            "Invalid JSON request.",
        )

    is_checked = data.get("is_checked")

    if type(is_checked) is not bool:

        return error_response(
            "is_checked must be a boolean.",
        )

    with transaction.atomic():

        activity = student_task_activities(
            membership,
        ).filter(
            pk=activity_id,
        ).select_for_update(
            of=("self",),
        ).first()

        if activity is None:

            return error_response(
                "Activity not found.",
                404,
            )

        enrollments = list(
            student_task_enrollments(
                membership,
            ).filter(
                subject_offering_id=(
                    activity.subject_offering_id
                ),
            )[:2]
        )

        if len(enrollments) != 1:

            return error_response(
                "Activity enrollment could not be resolved.",
                409,
            )

        enrollment = enrollments[0]

        checklist, created = (
            StudentTaskChecklist.objects
            .select_for_update()
            .get_or_create(

                activity=activity,

                enrollment=enrollment,

                defaults={

                    "is_checked": is_checked,

                    "checked_at": (
                        timezone.now()
                        if is_checked
                        else None
                    ),

                },

            )
        )

        if not created and checklist.is_checked != is_checked:

            checklist.is_checked = is_checked

            checklist.checked_at = (
                timezone.now()
                if is_checked
                else None
            )

            checklist.save(
                update_fields=[
                    "is_checked",
                    "checked_at",
                    "updated_at",
                ],
            )

        submission = ActivitySubmission.objects.filter(

            activity=activity,

            enrollment=enrollment,

        ).first()

        task = serialize_task(

            activity=activity,

            enrollment=enrollment,

            submission=submission,

            checklist=checklist,

        )

    return JsonResponse({

        "message": "Personal checklist updated.",

        "task": task,

    })
