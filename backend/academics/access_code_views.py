from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import (
    require_http_methods,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import (
    School,
    SchoolRoleAssignment,
)

from .models import (
    AccessCode,
    SubjectOffering,
    Section,
)

from .views import valid_id

from .enrollment_views import get_role_membership

from .access_code_service import (
    generate_access_code,
    hash_access_code,
    serialize_access_code,
)


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


def school_codes(membership):

    return AccessCode.objects.filter(
        school_id=membership.school_id,
    ).select_related(
        "subject_offering__subject",
        "subject_offering__section",
        "section",
    )


def valid_target(record):

    if record.code_type == AccessCode.CodeType.STUDENT:

        return SubjectOffering.objects.filter(
            pk=record.subject_offering_id,
            is_active=True,
            subject__school_id=record.school_id,
            subject__is_active=True,
            section__is_active=True,
            section__grade_level__school_id=record.school_id,
            section__grade_level__is_active=True,
        ).exists()

    return Section.objects.filter(
        pk=record.section_id,
        is_active=True,
        grade_level__school_id=record.school_id,
        grade_level__is_active=True,
    ).exists()


# ==========================================
# LIST AND GENERATE ACCESS CODES
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def manage_access_codes(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if request.method == "GET":

        records = school_codes(membership)

        code_type = request.GET.get("code_type")

        if code_type:

            if code_type not in AccessCode.CodeType.values:
                return error_response("Invalid code type.")

            records = records.filter(
                code_type=code_type,
            )

        return JsonResponse({
            "total_codes": records.count(),

            "codes": [
                serialize_access_code(record)
                for record in records[:100]
            ],
        })

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    code_type = data.get("code_type")

    if code_type not in AccessCode.CodeType.values:
        return error_response("Invalid code type.")

    target_id = data.get("target_id")

    if not valid_id(target_id):
        return error_response("Invalid target ID.")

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

        target_fields = {}

        if code_type == AccessCode.CodeType.STUDENT:

            target_fields["subject_offering_id"] = target_id

        else:

            target_fields["section_id"] = target_id

        candidate = AccessCode(
            school=school,
            code_type=code_type,
            **target_fields,
        )

        if not valid_target(candidate):

            return error_response(
                "Invalid or unauthorized target.",
                403,
            )

        now = timezone.now()

        existing = AccessCode.objects.filter(
            school=school,
            code_type=code_type,
            is_active=True,
            **target_fields,
        )

        existing.filter(
            expires_at__lte=now,
        ).update(
            is_active=False,
        )

        if existing.exists():

            return error_response(
                "An active code already exists.",
                409,
            )

        raw_code = generate_access_code()

        record = AccessCode.objects.create(
            school=school,
            created_by=membership,
            code_type=code_type,
            code_hash=hash_access_code(raw_code),
            expires_at=now + timedelta(days=30),
            **target_fields,
        )

    return JsonResponse({
        "message": "Access code generated.",
        "access_code": raw_code,
        "record": serialize_access_code(record),
    }, status=201)


# ==========================================
# REVOKE OR REGENERATE ACCESS CODE
# ==========================================

@require_POST
@csrf_protect
def change_access_code(request, code_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if not valid_id(code_id):
        return error_response("Invalid code ID.")

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    action = data.get("action")
    reason = data.get("reason")

    if action not in ("REVOKE", "REGENERATE"):
        return error_response("Invalid action.")

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 2000
    ):
        return error_response("Valid reason is required.")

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
            AccessCode.objects
            .select_for_update()
            .filter(
                pk=code_id,
                school=school,
            ).first()
        )

        if record is None:
            return error_response(
                "Access code not found.",
                404,
            )

        if not record.is_active:
            return error_response(
                "Access code is already inactive.",
                409,
            )

        if action == "REGENERATE":

            if not valid_target(record):
                return error_response(
                    "Target is unavailable.",
                    409,
                )

        now = timezone.now()

        record.is_active = False
        record.revoked_at = now
        record.revoked_by = membership
        record.revocation_reason = reason.strip()

        record.save(
            update_fields=[
                "is_active",
                "revoked_at",
                "revoked_by",
                "revocation_reason",
            ]
        )

        if action == "REVOKE":

            return JsonResponse({
                "message": "Access code revoked.",
                "record": serialize_access_code(record),
            })

        raw_code = generate_access_code()

        replacement = AccessCode.objects.create(
            school=school,
            created_by=membership,
            code_type=record.code_type,
            code_hash=hash_access_code(raw_code),
            subject_offering_id=record.subject_offering_id,
            section_id=record.section_id,
            expires_at=now + timedelta(days=30),
        )

    return JsonResponse({
        "message": "Access code regenerated.",
        "access_code": raw_code,
        "record": serialize_access_code(replacement),
    }, status=201)