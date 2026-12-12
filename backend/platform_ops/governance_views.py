
from django.db import transaction

from django.http import JsonResponse
from .configuration_views import page_number

from django.utils import timezone

from django.views.decorators.http import (
    require_GET,
    require_POST,
    require_http_methods,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import (
    School,
    SchoolRoleAssignment,
)

from academics.views import valid_id

from academics.enrollment_views import (
    get_role_membership,
)

from .permissions import (
    require_platform_admin,
    require_platform_developer,
)

from .models import GovernanceRequest, DeveloperAccessGrant, ReleaseCandidate
from .release_views import release_scope, current_validation
from .access_service import validate_access_request, validate_approval, active_role, current_developer_request
from .admin_revocation_service import lock_admin_lifecycle

from .governance_service import (
    valid_text,
    serialize_governance_request,
    record_governance_action,
)


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


def request_list(records, page=1):

    return JsonResponse({

        "total_requests": records.count(),
        "page": page, "page_size": 100,

        "requests": [

            serialize_governance_request(record)

            for record in records[(page-1)*100:page*100]
        ],
    })


# ==========================================
# SCHOOL WORKSPACE DEACTIVATION REQUEST
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def workspace_requests(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    records = GovernanceRequest.objects.filter(
        school_id=membership.school_id,
        request_type="WORKSPACE_DEACTIVATION",
    )

    if request.method == "GET":

        return request_list(records)

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    reason = data.get("reason")

    if not valid_text(reason, 5000):

        return error_response("Valid reason required.")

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

        if records.filter(
            status__in=["PENDING", "APPROVED"],
        ).exists():

            return error_response(
                "An open request already exists.",
                409,
            )

        record = GovernanceRequest.objects.create(

            request_type="WORKSPACE_DEACTIVATION",

            requested_by=request.user,

            requester_membership=membership,

            school=school,

            title=f"Deactivate {school.name}",

            reason=reason.strip(),
        )

        record_governance_action(

            record,

            request.user,

            "SCHOOL_ADMIN",

            "CREATE",

            "",

            reason.strip(),
        )

    return JsonResponse({

        "message": "Workspace request submitted.",

        "request": serialize_governance_request(record),

    }, status=201)


# ==========================================
# DEVELOPER REQUESTS
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def developer_requests(request):

    assignment, error = require_platform_developer(request)

    if error is not None:
        return error

    records = GovernanceRequest.objects.filter(
        requested_by=request.user,
        request_type__in=[
            "DEVELOPER_ACCESS",
            "DEPLOYMENT",
        ],
    )

    if request.method == "GET":

        page = page_number(request)
        if page is None:
            return error_response("Invalid page.")
        return request_list(records, page)

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    request_type = data.get("request_type")

    title = data.get("title")

    reason = data.get("reason")

    scope = data.get("scope", "")

    release_version = data.get("release_version", "")

    if request_type not in (
        "DEVELOPER_ACCESS",
        "DEPLOYMENT",
    ):

        return error_response("Invalid request type.")

    if not valid_text(title, 255):

        return error_response("Valid title required.")

    if not valid_text(reason, 5000):

        return error_response("Valid reason required.")

    if not isinstance(scope, str) or len(scope) > 255:

        return error_response("Invalid scope.")

    if (
        not isinstance(release_version, str)
        or len(release_version) > 100
    ):

        return error_response("Invalid release version.")

    access_fields = {}
    if request_type == "DEVELOPER_ACCESS":
        access_fields = validate_access_request(data)
        if access_fields is None:
            return error_response("Explicit resource, environment, permissions, duration and priority required.")

        if not valid_text(scope, 255):

            return error_response(
                "Access scope is required."
            )

        release_version = ""

    else:

        if type(data.get('release_id')) is not int or data['release_id'] <= 0:
            return error_response('A release_id is required for deployment.')

        scope = ""

    with transaction.atomic():
        lock_admin_lifecycle()
        if not active_role(request.user.pk, "PLATFORM_DEVELOPER"):
            return error_response("Platform access denied.", 403)

        if request_type == 'DEPLOYMENT':
            release = release_scope(request.user).select_for_update().filter(pk=data['release_id']).first()
            if not release:
                return error_response('Release not found.', 404)
            if release.target_environment != 'PRODUCTION' or current_validation(release) != 'VALIDATED':
                return error_response('Current staging-validated production release required.', 409)
            if release_version and release_version != release.version:
                return error_response('Release version mismatch.', 400)
            if release.deployment_requests.filter(status__in=['PENDING','APPROVED','EXECUTED']).exists():
                return error_response('Release already has an authorization or execution record.', 409)
            release_version = release.version
            access_fields = {'release': release, 'environment': release.target_environment}

        record = GovernanceRequest.objects.create(

            request_type=request_type,

            requested_by=request.user,

            title=title.strip(),

            reason=reason.strip(),

            scope=scope.strip(),

            release_version=release_version.strip(),
            **access_fields,
        )

        record_governance_action(

            record,

            request.user,

            "PLATFORM_DEVELOPER",

            "CREATE",

            "",

            reason.strip(),
        )

    return JsonResponse({

        "message": "Request submitted successfully.",

        "request": serialize_governance_request(record),

    }, status=201)


# ==========================================
# PLATFORM ADMIN REQUEST LIST
# ==========================================

@require_GET
def admin_governance_requests(request):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    records = GovernanceRequest.objects.all()

    request_type = request.GET.get("request_type")

    status = request.GET.get("status")

    if request_type:

        if request_type not in GovernanceRequest.RequestType.values:

            return error_response("Invalid request type.")

        records = records.filter(
            request_type=request_type,
        )

    if status:

        if status not in GovernanceRequest.Status.values:

            return error_response("Invalid status.")

        records = records.filter(status=status)

    page = page_number(request)
    if page is None:
        return error_response('Invalid page.')
    return request_list(records, page)


# ==========================================
# PLATFORM ADMIN REVIEW
# ==========================================

@require_POST
@csrf_protect
def review_governance_request(request, request_id):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    if not valid_id(request_id):

        return error_response("Invalid request ID.")

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response("Invalid JSON request.")

    decision = data.get("decision")

    reason = data.get("reason")

    if decision not in ("APPROVE", "REJECT"):

        return error_response("Invalid decision.")

    if not valid_text(reason, 5000):

        return error_response("Valid reason required.")

    with transaction.atomic():
        lock_admin_lifecycle()
        if not active_role(request.user.pk, "PLATFORM_ADMIN"):
            return error_response("Platform access denied.", 403)

        record = (
            GovernanceRequest.objects
            .select_for_update()
            .filter(pk=request_id)
            .first()
        )

        if record is None:

            return error_response(
                "Request not found.",
                404,
            )

        if record.request_type == "WORKSPACE_RESTORATION":
            return error_response(
                "Restoration review is not enabled pending approved revalidation policy.", 409,
            )

        if record.requested_by_id == request.user.pk:

            return error_response(
                "You cannot approve or review your own request.",
                403,
            )

        if record.status != "PENDING":

            return error_response(
                "Request has already been reviewed.",
                409,
            )

        if decision == "APPROVE" and record.request_type in ("DEVELOPER_ACCESS", "DEPLOYMENT") and not current_developer_request(record):
            return error_response("Developer authorization inactive or stale.", 409)

        if decision == 'APPROVE' and record.request_type == 'DEPLOYMENT':
            if not valid_deployment_release(record):
                return error_response('Linked, current QA-validated release required. Legacy requests must be rejected and resubmitted.', 409)

        grant_fields = None
        if decision == "APPROVE" and record.request_type == "DEVELOPER_ACCESS":
            grant_fields = validate_approval(record, data)
            if grant_fields is None:
                return error_response("Valid scoped approval and expiry required; legacy requests must be resubmitted.", 400)

        previous_status = record.status

        record.status = (
            "APPROVED"
            if decision == "APPROVE"
            else "REJECTED"
        )

        record.reviewed_by = request.user

        record.reviewed_at = timezone.now()

        record.review_reason = reason.strip()

        if (
            decision == "APPROVE"
            and record.request_type == "DEVELOPER_ACCESS"
        ):

            record.expires_at = grant_fields["expires_at"]

        record.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
                "review_reason",
                "expires_at",
            ]
        )

        if grant_fields is not None:
            DeveloperAccessGrant.objects.create(request=record, **grant_fields)

        record_governance_action(

            record,

            request.user,

            "PLATFORM_ADMIN",

            decision,

            previous_status,

            reason.strip(),
        )

    return JsonResponse({

        "message": "Request reviewed successfully.",

        "request": serialize_governance_request(record),
    })


# ==========================================
# EXECUTE APPROVED WORKSPACE DEACTIVATION
# ==========================================

@require_POST
@csrf_protect
def execute_workspace_deactivation(request, request_id):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    if not valid_id(request_id):

        return error_response("Invalid request ID.")

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response("Invalid JSON request.")

    reason = data.get("reason")

    if not valid_text(reason, 5000):

        return error_response("Valid reason required.")

    if data.get("confirm_deactivation") is not True:

        return error_response(
            "Explicit deactivation confirmation required."
        )

    with transaction.atomic():

        reference = GovernanceRequest.objects.filter(

            pk=request_id,

            request_type="WORKSPACE_DEACTIVATION",

        ).first()

        if reference is None:

            return error_response(
                "Request not found.",
                404,
            )

        school = School.objects.select_for_update().get(
            pk=reference.school_id,
        )

        record = (
            GovernanceRequest.objects
            .select_for_update()
            .get(pk=request_id)
        )

        if record.status != "APPROVED":

            return error_response(
                "Approved request required.",
                409,
            )

        if record.requested_by_id == request.user.pk:

            return error_response(
                "You cannot execute your own request.",
                403,
            )

        if not school.is_active:

            return error_response(
                "School already inactive.",
                409,
            )

        school.is_active = False

        school.save(
            update_fields=["is_active"],
        )

        previous_status = record.status

        record.status = "EXECUTED"

        record.executed_by = request.user

        record.executed_at = timezone.now()

        record.execution_result = "SUCCESS"

        record.save(
            update_fields=[
                "status",
                "executed_by",
                "executed_at",
                "execution_result",
            ]
        )

        record_governance_action(

            record,

            request.user,

            "PLATFORM_ADMIN",

            "EXECUTE",

            previous_status,

            reason.strip(),
        )

    return JsonResponse({

        "message": "School workspace deactivated.",

        "school_id": school.pk,

        "is_active": school.is_active,

        "request": serialize_governance_request(record),
    })


# ==========================================
# RECORD APPROVED DEPLOYMENT RESULT
# ==========================================

@require_POST
@csrf_protect
def record_deployment_result(request, request_id):

    assignment, error = require_platform_developer(request)

    if error is not None:
        return error

    if not valid_id(request_id):

        return error_response("Invalid request ID.")

    data = read_json(request)

    if not isinstance(data, dict):

        return error_response("Invalid JSON request.")

    result = data.get("result")

    reason = data.get("reason")

    if result not in ("SUCCESS", "FAILED"):

        return error_response("Invalid result.")

    if not valid_text(reason, 5000):

        return error_response("Valid execution notes required.")

    with transaction.atomic():
        lock_admin_lifecycle()
        if not active_role(request.user.pk, "PLATFORM_DEVELOPER"):
            return error_response("Platform access denied.", 403)

        record = (
            GovernanceRequest.objects
            .select_for_update()
            .filter(
                pk=request_id,
                requested_by=request.user,
                request_type="DEPLOYMENT",
            ).first()
        )

        if record is None:

            return error_response(
                "Request not found.",
                404,
            )

        if record.status != "APPROVED":

            return error_response(
                "Approved deployment required.",
                409,
            )

        if (
            record.reviewed_by_id is None
            or record.reviewed_by_id == request.user.pk
            or not active_role(record.reviewed_by_id, "PLATFORM_ADMIN")
        ):

            return error_response(
                "Independent approval required.",
                403,
            )

        if not valid_deployment_release(record):
            return error_response('Release authorization is stale or missing.', 409)
        if data.get('confirm_manual_result') is not True:
            return error_response('Explicit manual result confirmation required.')
        previous_status = record.status

        record.status = "EXECUTED"

        record.executed_by = request.user

        record.executed_at = timezone.now()

        record.execution_result = result

        record.save(
            update_fields=[
                "status",
                "executed_by",
                "executed_at",
                "execution_result",
            ]
        )

        record_governance_action(

            record,

            request.user,

            "PLATFORM_DEVELOPER",

            "RECORD_RESULT",

            previous_status,

            reason.strip(),
        )

    return JsonResponse({

        "message": "Deployment result recorded.",

        "request": serialize_governance_request(record),
    })


# ==========================================
# GOVERNANCE HISTORY
# ==========================================

@require_GET
def governance_history(request, request_id):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    record = GovernanceRequest.objects.filter(
        pk=request_id,
    ).first()

    if record is None:

        return error_response(
            "Request not found.",
            404,
        )

    history = record.history.select_related("actor")

    return JsonResponse({

        "request": serialize_governance_request(record),

        "history": [

            {
                "id": entry.pk,

                "actor": entry.actor.email,

                "actor_role": entry.actor_role,

                "action": entry.action,

                "previous_status": entry.previous_status,

                "new_status": entry.new_status,

                "reason": entry.reason,

                "created_at": entry.created_at.isoformat(),
            }

            for entry in history
        ],
    })

def valid_deployment_release(record):
    if not record.release_id or not current_developer_request(record):
        return False
    release = ReleaseCandidate.objects.filter(pk=record.release_id, owner_id=record.requested_by_id).first()
    return bool(release and release_scope(record.requested_by).filter(pk=release.pk).exists()
                and release.target_environment == 'PRODUCTION' and record.environment == 'PRODUCTION'
                and record.release_version == release.version and current_validation(release) == 'VALIDATED')
