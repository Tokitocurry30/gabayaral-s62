from django.db import transaction, IntegrityError
from django.http import JsonResponse

from django.views.decorators.http import (
    require_GET,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import (
    School,
    SchoolRoleAssignment,
)

from .models import SchoolManagementHistory

from .views import valid_id

from .enrollment_views import get_role_membership

from .management_service import (
    RESOURCE_MODELS,
    school_resources,
    resource_snapshot,
    archive_blocker,
    restore_blocker,
    record_management_action,
)


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# LIST ACTIVE AND ARCHIVED RECORDS
# ==========================================

@require_GET
def management_records(request, resource_type):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if resource_type not in RESOURCE_MODELS:

        return error_response(
            "Invalid resource type.",
            404,
        )

    records = school_resources(
        resource_type,
        membership.school_id,
    )

    status = request.GET.get("status", "ALL")

    if status == "ACTIVE":

        records = records.filter(is_active=True)

    elif status == "ARCHIVED":

        records = records.filter(is_active=False)

    elif status != "ALL":

        return error_response("Invalid status.")

    return JsonResponse({

        "resource_type": resource_type,

        "total_records": records.count(),

        "records": [
            resource_snapshot(record)
            for record in records.order_by("pk")[:200]
        ],
    })


# ==========================================
# EDIT, ARCHIVE AND RESTORE
# ==========================================

@require_POST
@csrf_protect
def manage_academic_record(
    request,
    resource_type,
    resource_id,
):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if resource_type not in RESOURCE_MODELS:

        return error_response(
            "Invalid resource type.",
            404,
        )

    if not valid_id(resource_id):

        return error_response("Invalid resource ID.")

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response("Invalid JSON request.")

    action = data.get("action")

    reason = data.get("reason")

    if action not in ("EDIT", "ARCHIVE", "RESTORE"):

        return error_response("Invalid action.")

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 2000
    ):

        return error_response(
            "A valid reason is required."
        )

    try:

        with transaction.atomic():

            school = (
                School.objects
                .select_for_update()
                .filter(
                    pk=membership.school_id,
                    is_active=True,
                ).first()
            )

            if school is None:

                return error_response(
                    "School unavailable.",
                    403,
                )

            record = (
                school_resources(
                    resource_type,
                    school.pk,
                )
                .select_for_update(of=("self",))
                .filter(pk=resource_id)
                .first()
            )

            if record is None:

                return error_response(
                    "Record not found.",
                    404,
                )

            previous_data = resource_snapshot(record)

            if action == "EDIT":

                if resource_type not in (
                    "grade-levels",
                    "sections",
                    "subjects",
                ):

                    return error_response(
                        "This resource cannot be edited directly."
                    )

                if not record.is_active:

                    return error_response(
                        "Restore the record before editing.",
                        409,
                    )

                allowed_fields = ["name"]

                if resource_type == "subjects":

                    allowed_fields.append("code")

                update_fields = []

                for field in allowed_fields:

                    if field not in data:
                        continue

                    value = data[field]

                    max_length = (
                        record._meta.get_field(field).max_length
                    )

                    if (
                        not isinstance(value, str)
                        or not value.strip()
                        or len(value.strip()) > max_length
                    ):

                        return error_response(
                            f"Invalid {field}."
                        )

                    value = value.strip()

                    if getattr(record, field) != value:

                        setattr(record, field, value)

                        update_fields.append(field)

                if not update_fields:

                    return error_response(
                        "No changes provided."
                    )

                record.save(
                    update_fields=update_fields,
                )

            elif action == "ARCHIVE":

                if not record.is_active:

                    return error_response(
                        "Record is already archived.",
                        409,
                    )

                blocker = archive_blocker(
                    resource_type,
                    record,
                )

                if blocker:

                    return error_response(
                        blocker,
                        409,
                    )

                record.is_active = False

                record.save(
                    update_fields=["is_active"],
                )

            elif action == "RESTORE":

                if record.is_active:

                    return error_response(
                        "Record is already active.",
                        409,
                    )

                blocker = restore_blocker(
                    resource_type,
                    record,
                )

                if blocker:

                    return error_response(
                        blocker,
                        409,
                    )

                record.is_active = True

                record.save(
                    update_fields=["is_active"],
                )

            new_data = resource_snapshot(record)

            record_management_action(
                membership=membership,
                resource_type=resource_type,
                resource_id=record.pk,
                action=action,
                previous_data=previous_data,
                new_data=new_data,
                reason=reason.strip(),
            )

    except IntegrityError:

        return error_response(
            "The operation conflicts with an existing record.",
            409,
        )

    return JsonResponse({

        "message": "Record updated successfully.",

        "action": action,

        "record": new_data,
    })


# ==========================================
# SCHOOL MANAGEMENT HISTORY
# ==========================================

@require_GET
def management_history(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    records = SchoolManagementHistory.objects.filter(
        school_id=membership.school_id,
    ).select_related(
        "actor__user",
    )

    resource_type = request.GET.get("resource_type")

    if resource_type:

        records = records.filter(
            resource_type=resource_type,
        )

    return JsonResponse({

        "total_records": records.count(),

        "history": [

            {
                "id": record.pk,

                "resource_type": record.resource_type,

                "resource_id": record.resource_id,

                "action": record.action,

                "actor": (
                    record.actor.user.get_full_name()
                    or record.actor.user.email
                ),

                "previous_data": record.previous_data,

                "new_data": record.new_data,

                "reason": record.reason,

                "created_at": record.created_at.isoformat(),
            }

            for record in records[:200]
        ],
    })