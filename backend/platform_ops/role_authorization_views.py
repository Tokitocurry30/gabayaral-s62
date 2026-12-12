from django.http import JsonResponse
from django.views.decorators.http import require_GET
from accounts.models import PlatformRoleAssignment
from .permissions import require_platform_admin, serialize_platform_user


@require_GET
def role_authorizations(request):
    assignment, error = require_platform_admin(request)
    if error is not None:
        return error
    records = PlatformRoleAssignment.objects.select_related("user").order_by("pk")
    try:
        page = int(request.GET.get("page", "1"))
    except (ValueError, TypeError):
        page = 0
    if not 1 <= page <= 100000:
        return JsonResponse({"error": "Invalid page."}, status=400)
    role = request.GET.get("role")
    if role is not None:
        if role not in PlatformRoleAssignment.Role.values:
            return JsonResponse({"error": "Invalid role."}, status=400)
        records = records.filter(role=role)
    total = records.count()
    rows = []
    for item in records[(page - 1)*50:page*50]:
        row = serialize_platform_user(item)
        row.update(assignment_id=item.pk, account_active=item.user.is_active,
                   effective_active=item.is_active and item.user.is_active,
                   created_at=item.created_at.isoformat())
        rows.append(row)
    response = JsonResponse({"total": total, "page": page, "page_size": 50,
                             "assignments": rows, "can_manage_roles": True, "manageable_roles": ["PLATFORM_DEVELOPER", "PLATFORM_ADMIN"] if assignment.is_senior else ["PLATFORM_DEVELOPER"], "can_revoke_admin": assignment.is_senior, "can_appoint_admin": False, "can_reactivate_roles": assignment.is_senior})
    response["Cache-Control"] = "private, no-store"
    return response


from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from accounts.views import read_json
from .models import PlatformRoleHistory, DeveloperAccessGrant, GovernanceRequest, GovernanceHistory
from .admin_revocation_service import lock_admin_lifecycle
from .access_service import active_role


def failure(message, status=400):
    return JsonResponse({'error': message}, status=status)


def reason_from(data):
    if not isinstance(data, dict):
        return None
    reason = data.get('reason')
    return reason.strip() if isinstance(reason, str) and 0 < len(reason.strip()) <= 4000 else None


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def appoint_developer(request):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    lock_admin_lifecycle()
    if not active_role(request.user.pk, "PLATFORM_ADMIN"):
        return failure("Platform access denied.", 403)
    data = read_json(request)
    reason = reason_from(data)
    if not reason or set(data) != {'user_id', 'reason'} or type(data['user_id']) is not int or not 1 <= data['user_id'] <= 9223372036854775807:
        return failure('Valid user_id and reason required.')
    if data['user_id'] == request.user.pk:
        return failure('Independent authorization required.', 403)
    target = get_user_model().objects.select_for_update().filter(pk=data['user_id'], is_active=True, is_email_verified=True).first()
    if target is None:
        return failure('Eligible verified active account not found.', 404)
    if PlatformRoleAssignment.objects.filter(user=target).exists():
        return failure('Existing platform assignment requires separate authorization or revalidation.', 409)
    if not PlatformRoleAssignment.objects.filter(user=request.user, user__is_active=True, role='PLATFORM_ADMIN', is_active=True).exists():
        return failure('Platform access denied.', 403)
    record = PlatformRoleAssignment.objects.create(user=target, role='PLATFORM_DEVELOPER', is_active=True, is_senior=False)
    PlatformRoleHistory.objects.create(assignment=record, actor=request.user, action='APPOINT', previous_active=False, new_active=True, reason=reason)
    return JsonResponse({'assignment_id':record.pk, 'user_id':target.pk, 'role':record.role, 'is_active':True}, status=201)


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def revoke_developer_role(request, assignment_id):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    lock_admin_lifecycle()
    if not active_role(request.user.pk, "PLATFORM_ADMIN"):
        return failure("Platform access denied.", 403)
    data = read_json(request)
    reason = reason_from(data)
    if not reason or set(data) != {'reason'}:
        return failure('Valid reason required.')
    if PlatformRoleAssignment.objects.filter(pk=assignment_id, role='PLATFORM_ADMIN').exists():
        from .admin_revocation_service import revoke_admin, RevocationError
        try:
            record = revoke_admin(request.user.pk, assignment_id, reason)
        except RevocationError as exc:
            return failure(str(exc), exc.status)
        return JsonResponse({'assignment_id':record.pk, 'is_active':False, 'is_senior':False})
    record = PlatformRoleAssignment.objects.select_for_update().filter(pk=assignment_id).first()
    if record is None:
        return failure('Assignment not found.', 404)
    if record.user_id == request.user.pk or record.role != 'PLATFORM_DEVELOPER':
        return failure('Independent Developer role authorization required.', 403)
    if not record.is_active:
        return failure('Assignment already inactive.', 409)
    record.is_active = False
    record.save(update_fields=['is_active'])
    # Retain existing grants but permanently revoke those still unrevoked.
    count = DeveloperAccessGrant.objects.filter(request__requested_by_id=record.user_id, revoked_at__isnull=True).update(revoked_at=timezone.now(), revoked_by=request.user, revocation_reason='Developer role revoked.')
    outstanding = list(GovernanceRequest.objects.select_for_update().filter(requested_by_id=record.user_id, request_type__in=['DEVELOPER_ACCESS','DEPLOYMENT'], status__in=['PENDING','APPROVED']).order_by('pk'))
    for item in outstanding:
        previous = item.status
        item.status = 'CANCELLED'
        item.save(update_fields=['status'])
        GovernanceHistory.objects.create(governance_request=item, actor=request.user, actor_role='PLATFORM_ADMIN', action='CANCEL_ON_REVOCATION', previous_status=previous, new_status='CANCELLED', reason='Developer role revoked.')
    PlatformRoleHistory.objects.create(assignment=record, actor=request.user, action='REVOKE', previous_active=True, new_active=False, reason=reason)
    return JsonResponse({'assignment_id':record.pk,'is_active':False,'revoked_grants':count})


@never_cache
@require_GET
def role_authorization_history(request, assignment_id):
    viewer, error = require_platform_admin(request)
    if error is not None:
        return error
    if not PlatformRoleAssignment.objects.filter(pk=assignment_id).exists():
        return failure('Assignment not found.',404)
    try:
        page = int(request.GET.get('page','1'))
        if not 1 <= page <= 1000000: raise ValueError
    except ValueError:
        return failure('Invalid page.')
    records = PlatformRoleHistory.objects.filter(assignment_id=assignment_id).order_by('-created_at','-pk')
    return JsonResponse({'total':records.count(),'page':page,'history':[{'id':r.pk,'actor_id':r.actor_id,'action':r.action,'actor_role':r.actor_role,'previous_senior':r.previous_senior,'new_senior':r.new_senior,'previous_active':r.previous_active,'new_active':r.new_active,'reason':r.reason,'prior_revocation_id':r.prior_revocation_id,'security_clearance':r.security_clearance if viewer.is_senior else None,'created_at':r.created_at.isoformat()} for r in records[(page-1)*50:page*50]]})


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def reactivate_developer(request, assignment_id):
    from .permissions import require_senior_platform_admin
    from .admin_revocation_service import lock_admin_lifecycle
    from .models import GovernanceRequest, GovernanceHistory, SecurityIncident, RecoveryRecord
    _, error = require_senior_platform_admin(request)
    if error is not None:
        return error
    data = read_json(request)
    reason = reason_from(data)
    if not reason or set(data) != {'reason', 'security_clearance', 'scope_revalidated'} or data['scope_revalidated'] is not True:
        return failure('Reason, security clearance and explicit scope revalidation required.')
    clearance = data['security_clearance']
    if not isinstance(clearance, str) or not 1 <= len(clearance.strip()) <= 4000:
        return failure('Valid security clearance required.')
    lock_admin_lifecycle()
    if not PlatformRoleAssignment.objects.select_for_update().filter(user=request.user, user__is_active=True, role='PLATFORM_ADMIN', is_active=True, is_senior=True).exists():
        return failure('Senior Administrator authority required.', 403)
    record = PlatformRoleAssignment.objects.select_for_update().filter(pk=assignment_id, role='PLATFORM_DEVELOPER').first()
    if record is None:
        return failure('Developer assignment not found.', 404)
    if record.user_id == request.user.pk:
        return failure('Independent authorization required.', 403)
    if record.is_active:
        return failure('Developer assignment already active.', 409)
    target = get_user_model().objects.select_for_update().filter(pk=record.user_id, is_active=True, is_email_verified=True, registration_pending=False).first()
    if target is None or target.is_superuser or PlatformRoleAssignment.objects.filter(user_id=record.user_id, role='PLATFORM_ADMIN', is_active=True).exists():
        return failure('Eligible verified Developer-only account required.', 409)
    prior = PlatformRoleHistory.objects.filter(assignment=record).order_by('-created_at','-pk').first()
    if prior is None or prior.action != 'REVOKE' or prior.new_active:
        return failure('Recorded prior revocation required.', 409)
    # Do not silently restore access to previously assigned sensitive cases.
    if SecurityIncident.objects.filter(assigned_to=target).exclude(status='CLOSED').exists() or RecoveryRecord.objects.filter(assigned_to=target).exists():
        return failure('Existing sensitive assignments require separate reassignment or revalidation.', 409)
    requests = list(GovernanceRequest.objects.select_for_update().filter(requested_by=target, request_type__in=['DEVELOPER_ACCESS','DEPLOYMENT'], status__in=['PENDING','APPROVED']).order_by('pk'))
    now = timezone.now()
    revoked = DeveloperAccessGrant.objects.filter(request__requested_by=target, revoked_at__isnull=True).update(revoked_at=now, revoked_by=request.user, revocation_reason='Fresh Developer authorization; old grants invalidated.')
    for item in requests:
        previous = item.status
        item.status = 'CANCELLED'
        item.save(update_fields=['status'])
        GovernanceHistory.objects.create(governance_request=item, actor=request.user, actor_role='SENIOR_PLATFORM_ADMIN', action='CANCEL_ON_REACTIVATION', previous_status=previous, new_status='CANCELLED', reason='Fresh Developer authorization requires new requests.')
    record.is_active = True
    record.save(update_fields=['is_active'])
    history = PlatformRoleHistory.objects.create(assignment=record, actor=request.user, actor_role='SENIOR_PLATFORM_ADMIN', action='REACTIVATE', previous_active=False, new_active=True, reason=reason, prior_revocation=prior, security_clearance=clearance.strip())
    return JsonResponse({'assignment_id':record.pk,'is_active':True,'history_id':history.pk,'prior_revocation_id':prior.pk,'revoked_grants':revoked,'cancelled_requests':len(requests)})
