
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import (
    require_GET,
    require_POST,
)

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
    SchoolRoleAssignment,
    GuardianConnectionRequest,
    GuardianStudentLink,
    GuardianRequestReferral,
)

from .guardian_verification_service import (
    teacher_section_ids,
    eligible_guardian_requests,
    serialize_guardian_request,
)

from communications.school_admin_notification_service import (
    notify_school_admins,
)


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


def reviewable_requests(membership, administrator=False):

    records = eligible_guardian_requests(membership)

    if administrator:

        return records.filter(
            referral__isnull=False,
            referral__resolved_at__isnull=True,
        )

    return records.filter(
        section_enrollment__section_id__in=(
            teacher_section_ids(membership)
        ),
        referral__isnull=True,
    )


# ==========================================
# TEACHER GUARDIAN REQUEST LIST
# ==========================================

@require_GET
def teacher_guardian_requests(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    records = reviewable_requests(membership)

    return JsonResponse({

        "total_requests": records.count(),

        "requests": [

            serialize_guardian_request(record)

            for record in records.order_by(
                "-created_at",
                "-pk",
            )[:100]
        ],
    })


# ==========================================
# ADMIN REFERRED REQUEST LIST
# ==========================================

@require_GET
def referred_guardian_requests(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    records = reviewable_requests(
        membership,
        administrator=True,
    )

    return JsonResponse({

        "total_requests": records.count(),

        "requests": [

            serialize_guardian_request(record)

            for record in records.order_by(
                "-created_at",
                "-pk",
            )[:100]
        ],
    })


# ==========================================
# SHARED GUARDIAN REVIEW WORKFLOW
# ==========================================

def process_guardian_review(
    request,
    request_id,
    administrator=False,
):

    role = (
        SchoolRoleAssignment.Role.SCHOOL_ADMIN
        if administrator
        else SchoolRoleAssignment.Role.TEACHER
    )

    membership, error = get_role_membership(
        request,
        role,
    )

    if error is not None:
        return error

    if not valid_id(request_id):
        return error_response("Invalid request ID.")

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    decision = data.get("decision")

    reason = data.get("reason")

    allowed_decisions = (
        ("APPROVE", "REJECT")
        if administrator
        else ("APPROVE", "REJECT", "REFER")
    )

    if decision not in allowed_decisions:

        return error_response("Invalid decision.")

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 2000
    ):

        return error_response(
            "A valid reason is required."
        )

    if (
        decision == "APPROVE"
        and data.get("identity_verified") is not True
    ):

        return error_response(
            "Guardian identity and relationship must be verified."
        )

    with transaction.atomic():

        school = School.objects.select_for_update().filter(
            pk=membership.school_id,
            is_active=True,
        ).first()

        if school is None:

            return error_response(
                "School unavailable.",
                403,
            )

        record = (
            reviewable_requests(
                membership,
                administrator=administrator,
            )
            .select_for_update(of=("self",))
            .filter(pk=request_id)
            .first()
        )

        if record is None:

            return error_response(
                "Request unavailable or unauthorized.",
                404,
            )

        # Prevent a guardian from reviewing
        # their own connection request.

        if record.guardian.user_id == membership.user_id:

            return error_response(
                "You cannot review your own guardian request.",
                403,
            )

        previous_data = {

            "status": record.status,

            "is_referred": administrator,
        }

        now = timezone.now()

        # ----------------------------------
        # REFER TO SCHOOL ADMINISTRATOR
        # ----------------------------------

        if decision == "REFER":

            GuardianRequestReferral.objects.create(
                connection_request=record,
                referred_by=membership,
                reason=reason.strip(),
            )

            # Notify active School Administrators
            # belonging to the same school.

            notify_school_admins(
                school_id=membership.school_id,
                title="Guardian request referred",
                message=(
                    "A guardian connection request has been "
                    "referred for administrator review."
                ),
                category="guardian",
                related_type="GUARDIAN_CONNECTION_REQUEST",
                related_id=record.pk,
                idempotency_key=(
                    f"guardian-referral:{record.pk}"
                ),
            )

            record_management_action(
                membership=membership,
                resource_type="guardian-requests",
                resource_id=record.pk,
                action="REFER",
                previous_data=previous_data,
                new_data={
                    "status": record.status,
                    "is_referred": True,
                },
                reason=reason.strip(),
            )

            return JsonResponse({

                "message": (
                    "Request referred to the school administrator."
                ),

                "request_id": record.pk,

                "status": "PENDING",

                "is_referred": True,
            })

        # ----------------------------------
        # APPROVE GUARDIAN CONNECTION
        # ----------------------------------

        link = None

        if decision == "APPROVE":

            link, created = (
                GuardianStudentLink.objects.get_or_create(
                    guardian=record.guardian,
                    section_enrollment=record.section_enrollment,
                    defaults={
                        "relationship": record.relationship,
                        "verified_by": membership,
                        "is_active": True,
                    },
                )
            )

            if not link.is_active:

                return error_response(
                    "Previously revoked connection requires separate review.",
                    409,
                )

            record.status = (
                GuardianConnectionRequest.Status.APPROVED
            )

        # ----------------------------------
        # REJECT GUARDIAN CONNECTION
        # ----------------------------------

        else:

            record.status = (
                GuardianConnectionRequest.Status.REJECTED
            )

        record.reviewed_by = membership

        record.reviewed_at = now

        record.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
            ]
        )

        # Resolve referral if reviewed by admin.

        if administrator:

            referral = (
                GuardianRequestReferral.objects
                .select_for_update()
                .get(connection_request=record)
            )

            referral.resolved_by = membership

            referral.resolved_at = now

            referral.save(
                update_fields=[
                    "resolved_by",
                    "resolved_at",
                ]
            )

        record_management_action(

            membership=membership,

            resource_type="guardian-requests",

            resource_id=record.pk,

            action=decision,

            previous_data=previous_data,

            new_data={
                "status": record.status,
                "guardian_link_id": (
                    link.pk if link else None
                ),
            },

            reason=reason.strip(),
        )

    return JsonResponse({

        "message": "Guardian request reviewed successfully.",

        "request_id": record.pk,

        "status": record.status,

        "guardian_link_id": (
            link.pk if link else None
        ),
    })


# ==========================================
# TEACHER REVIEW
# ==========================================

@require_POST
@csrf_protect
def teacher_review_guardian(request, request_id):

    return process_guardian_review(
        request,
        request_id,
        administrator=False,
    )


# ==========================================
# ADMIN REVIEW
# ==========================================

@require_POST
@csrf_protect
def admin_review_referred_guardian(request, request_id):

    return process_guardian_review(
        request,
        request_id,
        administrator=True,
    )


# ==========================================
# ADMIN REVOKE GUARDIAN CONNECTION
# ==========================================

@require_POST
@csrf_protect
def revoke_guardian_connection(request, link_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if not valid_id(link_id):

        return error_response("Invalid connection ID.")

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response("Invalid JSON request.")

    reason = data.get("reason")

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
            pk=membership.school_id,
            is_active=True,
        ).first()

        if school is None:

            return error_response(
                "School unavailable.",
                403,
            )

        link = (
            GuardianStudentLink.objects
            .select_for_update(of=("self",))
            .filter(
                pk=link_id,
                guardian__school_id=membership.school_id,
                section_enrollment__membership__school_id=(
                    membership.school_id
                ),
                section_enrollment__section__grade_level__school_id=(
                    membership.school_id
                ),
            ).first()
        )

        if link is None:

            return error_response(
                "Guardian connection not found.",
                404,
            )

        if not link.is_active:

            return error_response(
                "Connection already inactive.",
                409,
            )

        link.is_active = False

        link.save(
            update_fields=["is_active"],
        )

        record_management_action(

            membership=membership,

            resource_type="guardian-links",

            resource_id=link.pk,

            action="REVOKE",

            previous_data={
                "is_active": True,
            },

            new_data={
                "is_active": False,
            },

            reason=reason.strip(),
        )

    return JsonResponse({

        "message": "Guardian connection revoked.",

        "guardian_link_id": link.pk,

        "is_active": False,
    })
