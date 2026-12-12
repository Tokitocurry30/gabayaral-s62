from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_protect
from accounts.views import read_json
from .models import DeveloperAccessGrant, GovernanceRequest
from .permissions import require_platform_admin, require_platform_developer
from .governance_service import valid_text, record_governance_action
from .access_service import grant_is_active, active_role
from .admin_revocation_service import lock_admin_lifecycle


def serialize(grant):
    r = grant.request
    return {"id": grant.pk, "request_id": r.pk, "developer_id": r.requested_by_id,
            "resource": r.resource, "environment": r.environment,
            "approved_permissions": grant.approved_permissions,
            "expires_at": grant.expires_at.isoformat(),
            "revoked_at": grant.revoked_at.isoformat() if grant.revoked_at else None,
            "active": grant_is_active(grant)}


def listing(request, admin):
    _, error = (require_platform_admin if admin else require_platform_developer)(request)
    if error is not None:
        return error
    records = DeveloperAccessGrant.objects.select_related("request").order_by("-pk")
    if not admin:
        records = records.filter(request__requested_by=request.user)
    try:
        page = int(request.GET.get("page", "1"))
        if not 1 <= page <= 1000000:
            raise ValueError
    except ValueError:
        return JsonResponse({"error": "Invalid page."}, status=400)
    return JsonResponse({"total": records.count(), "page": page, "page_size": 50, "grants": [serialize(g) for g in records[(page-1)*50:page*50]]})

@require_GET
def admin_access_grants(request):
    return listing(request, True)

@require_GET
def developer_access_grants(request):
    return listing(request, False)

@require_POST
@csrf_protect
def revoke_access_grant(request, grant_id):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    data = read_json(request)
    if not isinstance(data, dict) or not valid_text(data.get("reason"), 5000):
        return JsonResponse({"error": "Valid reason required."}, status=400)
    with transaction.atomic():
        lock_admin_lifecycle()
        if not active_role(request.user.pk, "PLATFORM_ADMIN"):
            return JsonResponse({"error": "Platform access denied."}, status=403)
        grant = DeveloperAccessGrant.objects.select_for_update().filter(pk=grant_id).first()
        if grant is None:
            return JsonResponse({"error": "Grant not found."}, status=404)
        record = GovernanceRequest.objects.select_for_update().get(pk=grant.request_id)
        if record.requested_by_id == request.user.pk:
            return JsonResponse({"error": "Independent administrator required."}, status=403)
        if grant.revoked_at is not None:
            return JsonResponse({"error": "Grant already revoked."}, status=409)
        grant.revoked_at = timezone.now()
        grant.revoked_by = request.user
        grant.revocation_reason = data["reason"].strip()
        grant.save(update_fields=["revoked_at", "revoked_by", "revocation_reason"])
        record_governance_action(record, request.user, "PLATFORM_ADMIN", "REVOKE_ACCESS", record.status, grant.revocation_reason)
    return JsonResponse({"grant": serialize(grant)})
