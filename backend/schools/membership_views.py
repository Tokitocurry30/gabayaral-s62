from django.db import transaction
from django.http import JsonResponse

from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from academics.views import valid_id

from academics.enrollment_views import (
    get_role_membership,
)

from academics.management_service import (
    record_management_action,
)

from .models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
)


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# MANAGE SCHOOL MEMBERSHIP STATUS
# ==========================================

@require_POST
@csrf_protect
def update_membership_status(request, membership_id):

    administrator, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if not valid_id(membership_id):

        return error_response("Invalid membership ID.")

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response("Invalid JSON request.")

    action = data.get("action")

    reason = data.get("reason")

    allowed_actions = {

        "SUSPEND": SchoolMembership.Status.SUSPENDED,

        "DEACTIVATE": SchoolMembership.Status.INACTIVE,
    }

    if not isinstance(action, str):

        return error_response("Invalid action.")

    if action not in allowed_actions:

        return error_response("Invalid action.")

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 2000
    ):

        return error_response(
            "A valid reason is required."
        )

    with transaction.atomic():

        school = School.objects.select_for_update().filter(
            pk=administrator.school_id,
            is_active=True,
        ).first()

        if school is None:

            return error_response(
                "School unavailable.",
                403,
            )

        membership = (
            SchoolMembership.objects
            .select_for_update()
            .filter(
                pk=membership_id,
                school=school,
            ).first()
        )

        if membership is None:

            return error_response(
                "Membership not found.",
                404,
            )

        if membership.pk == administrator.pk:

            return error_response(
                "You cannot modify your own membership.",
                403,
            )

        # Administrator membership changes require
        # a separate governance workflow.

        protected_role = (
            SchoolRoleAssignment.objects.filter(
                membership=membership,
                role=SchoolRoleAssignment.Role.SCHOOL_ADMIN,
            ).exists()
        )

        if protected_role:

            return error_response(
                "Administrator membership is protected.",
                403,
            )

        new_status = allowed_actions[action]

        allowed_transitions = {

            "SUSPEND": [
                SchoolMembership.Status.ACTIVE,
            ],

            "DEACTIVATE": [
                SchoolMembership.Status.ACTIVE,
                SchoolMembership.Status.SUSPENDED,
            ],
        }

        if membership.status not in allowed_transitions[action]:

            return error_response(
                "Invalid membership status transition.",
                409,
            )

        previous_data = {

            "membership_id": membership.pk,

            "status": membership.status,
        }

        membership.status = new_status

        membership.save(
            update_fields=["status"],
        )

        new_data = {

            "membership_id": membership.pk,

            "status": membership.status,
        }

        record_management_action(

            membership=administrator,

            resource_type="school-memberships",

            resource_id=membership.pk,

            action=action,

            previous_data=previous_data,

            new_data=new_data,

            reason=reason.strip(),
        )

    return JsonResponse({

        "message": "Membership status updated.",

        "membership": new_data,
    })