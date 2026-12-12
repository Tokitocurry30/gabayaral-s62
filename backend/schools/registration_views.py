
import re

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import (
    require_GET,
    require_POST,
)

from accounts.views import read_json
from accounts.models import PlatformRoleAssignment

from .models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
    SchoolRegistrationRequest,
)

from .registration_service import serialize_registration


User = get_user_model()


# ==========================================
# SHARED HELPERS
# ==========================================

def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


def valid_text(value, max_length):

    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value.strip()) <= max_length
    )


def is_platform_admin(user):

    if not user.is_authenticated or not user.is_active:
        return False

    return PlatformRoleAssignment.objects.filter(
        user=user,
        role=PlatformRoleAssignment.Role.PLATFORM_ADMIN,
        is_active=True,
    ).exists()


def eligible_requester(user):

    return (
        user.is_active
        and user.is_email_verified
        and not user.registration_pending
    )


# ==========================================
# SUBMIT SCHOOL REGISTRATION REQUEST
# ==========================================

@require_POST
@csrf_protect
def submit_school_registration(request):

    if not request.user.is_authenticated:

        return error_response(
            "Authentication required.",
            401,
        )

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response(
            "Invalid JSON request."
        )

    school_name = data.get("school_name")
    school_code = data.get("school_code")

    registration_details = data.get(
        "registration_details"
    )

    if not valid_text(school_name, 255):

        return error_response(
            "A valid school name is required."
        )

    if not valid_text(school_code, 50):

        return error_response(
            "A valid school code is required."
        )

    if not valid_text(registration_details, 5000):

        return error_response(
            "Registration details are required."
        )

    school_name = school_name.strip()
    school_code = school_code.strip().upper()

    registration_details = (
        registration_details.strip()
    )

    if not re.fullmatch(
        r"[A-Z0-9_-]{1,50}",
        school_code,
    ):

        return error_response(
            "School code may contain letters, "
            "numbers, hyphens and underscores only."
        )

    try:

        with transaction.atomic():

            user = User.objects.select_for_update().get(
                pk=request.user.pk,
            )

            if not eligible_requester(user):

                return error_response(
                    "A verified active account is required.",
                    403,
                )

            if School.objects.filter(
                code__iexact=school_code,
            ).exists():

                return error_response(
                    "School code is unavailable.",
                    409,
                )

            if SchoolRegistrationRequest.objects.filter(
                school_code__iexact=school_code,
                status=(
                    SchoolRegistrationRequest.Status.PENDING
                ),
            ).exists():

                return error_response(
                    "School code is unavailable.",
                    409,
                )

            record = SchoolRegistrationRequest.objects.create(
                requested_by=user,
                school_name=school_name,
                school_code=school_code,
                registration_details=registration_details,
                status=(
                    SchoolRegistrationRequest.Status.PENDING
                ),
            )

    except IntegrityError:

        return error_response(
            "Registration conflicts with an existing request.",
            409,
        )

    return JsonResponse({

        "message": (
            "School registration submitted for review."
        ),

        "registration": serialize_registration(record),

    }, status=201)


# ==========================================
# VIEW OWN SCHOOL REGISTRATION REQUESTS
# ==========================================

@require_GET
def my_school_registrations(request):

    if not request.user.is_authenticated:

        return error_response(
            "Authentication required.",
            401,
        )

    if not request.user.is_active:

        return error_response(
            "Account is inactive.",
            403,
        )

    records = (
        SchoolRegistrationRequest.objects
        .select_related("requested_by")
        .filter(
            requested_by=request.user,
        )
    )

    return JsonResponse({

        "total": records.count(),

        "registrations": [
            serialize_registration(record)
            for record in records[:100]
        ],

    })


# ==========================================
# PLATFORM ADMIN - LIST REGISTRATIONS
# ==========================================

@require_GET
def admin_school_registrations(request):

    if not request.user.is_authenticated:

        return error_response(
            "Authentication required.",
            401,
        )

    if not is_platform_admin(request.user):

        return error_response(
            "Platform Administrator access required.",
            403,
        )

    status_filter = request.GET.get(
        "status",
        "ALL",
    ).strip().upper()

    allowed_statuses = [
        "ALL",
        "PENDING",
        "APPROVED",
        "REJECTED",
    ]

    if status_filter not in allowed_statuses:

        return error_response(
            "Invalid registration status."
        )

    records = (
        SchoolRegistrationRequest.objects
        .select_related("requested_by")
        .all()
    )

    if status_filter != "ALL":

        records = records.filter(
            status=status_filter,
        )

    try:
        page = int(request.GET.get("page", "1"))
        if not 1 <= page <= 1000000:
            raise ValueError
    except ValueError:
        return error_response("Invalid page.")

    return JsonResponse({

        "total": records.count(),
        "page": page,
        "page_size": 100,

        "registrations": [
            serialize_registration(record)
            for record in records.order_by("-created_at", "-pk")[(page-1)*100:page*100]
        ],

    })


# ==========================================
# PLATFORM ADMIN - APPROVE OR REJECT
# ==========================================

@require_POST
@csrf_protect
def review_school_registration(
    request,
    registration_id,
):

    if not request.user.is_authenticated:

        return error_response(
            "Authentication required.",
            401,
        )

    if not is_platform_admin(request.user):

        return error_response(
            "Platform Administrator access required.",
            403,
        )

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response(
            "Invalid JSON request."
        )

    action = data.get("action")
    reason = data.get("reason")

    if action not in ("APPROVE", "REJECT"):

        return error_response(
            "Action must be APPROVE or REJECT."
        )

    if not valid_text(reason, 2000):

        return error_response(
            "A review reason is required."
        )

    reason = reason.strip()

    try:

        with transaction.atomic():

            record = (
                SchoolRegistrationRequest.objects
                .select_for_update()
                .filter(
                    pk=registration_id,
                ).first()
            )

            if record is None:

                return error_response(
                    "Registration request not found.",
                    404,
                )

            # Administrators cannot approve or reject
            # their own registration requests.

            if record.requested_by_id == request.user.pk:

                return error_response(
                    "You cannot review your own request.",
                    403,
                )

            # Lock both users in consistent ID order.

            locked_users = {
                user.pk: user
                for user in User.objects
                .select_for_update()
                .filter(
                    pk__in=[
                        request.user.pk,
                        record.requested_by_id,
                    ],
                )
                .order_by("pk")
            }

            reviewer = locked_users.get(
                request.user.pk
            )

            requester = locked_users.get(
                record.requested_by_id
            )

            if reviewer is None or not reviewer.is_active:

                return error_response(
                    "Reviewer account is inactive.",
                    403,
                )

            admin_role = (
                PlatformRoleAssignment.objects
                .select_for_update()
                .filter(
                    user=reviewer,
                    role=(
                        PlatformRoleAssignment.Role.PLATFORM_ADMIN
                    ),
                    is_active=True,
                ).first()
            )

            if admin_role is None:

                return error_response(
                    "Platform Administrator access required.",
                    403,
                )

            if (
                record.status
                != SchoolRegistrationRequest.Status.PENDING
            ):

                return error_response(
                    "This registration has already been reviewed.",
                    409,
                )

            now = timezone.now()

            # ======================================
            # REJECT REGISTRATION
            # ======================================

            if action == "REJECT":

                record.status = (
                    SchoolRegistrationRequest.Status.REJECTED
                )

                record.reviewed_by = reviewer
                record.reviewed_at = now
                record.review_reason = reason

                record.save(
                    update_fields=[
                        "status",
                        "reviewed_by",
                        "reviewed_at",
                        "review_reason",
                    ],
                )

                return JsonResponse({

                    "message": (
                        "School registration rejected."
                    ),

                    "registration": (
                        serialize_registration(record)
                    ),

                })

            # ======================================
            # APPROVE REGISTRATION
            # ======================================

            if requester is None or not eligible_requester(
                requester
            ):

                return error_response(
                    "Requester must have a verified "
                    "active account.",
                    409,
                )

            if School.objects.filter(
                code__iexact=record.school_code,
            ).exists():

                return error_response(
                    "School code is unavailable.",
                    409,
                )

            # Create the approved school workspace.

            school = School.objects.create(
                name=record.school_name,
                code=record.school_code,
                is_active=True,
            )

            # Create the authorized school membership.

            membership = SchoolMembership.objects.create(
                user=requester,
                school=school,
                status=SchoolMembership.Status.ACTIVE,
            )

            # Grant the School Administrator role
            # only within the approved workspace.

            SchoolRoleAssignment.objects.create(
                membership=membership,
                role=SchoolRoleAssignment.Role.SCHOOL_ADMIN,
                is_active=True,
            )

            # Record the authorization decision.

            record.status = (
                SchoolRegistrationRequest.Status.APPROVED
            )

            record.approved_school = school
            record.reviewed_by = reviewer
            record.reviewed_at = now
            record.review_reason = reason

            record.save(
                update_fields=[
                    "status",
                    "approved_school",
                    "reviewed_by",
                    "reviewed_at",
                    "review_reason",
                ],
            )

    except IntegrityError:

        return error_response(
            "Registration conflicts with existing records.",
            409,
        )

    return JsonResponse({

        "message": (
            "School registration approved successfully."
        ),

        "registration": serialize_registration(record),

        "school": {
            "id": school.pk,
            "name": school.name,
            "code": school.code,
            "is_active": school.is_active,
        },

        "membership_id": membership.pk,

        "role": "SCHOOL_ADMIN",

    }, status=200)
