from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from accounts.views import read_json
from .admin_revocation_service import lock_admin_lifecycle
from .permissions import require_platform_admin, require_platform_developer
from .models import GovernanceRequest
from .governance_service import serialize_governance_request, record_governance_action, valid_text
from .release_views import release_scope
from .access_service import active_role
from .approval_freshness import current_admin_approval


def error(message, status=400):
    return JsonResponse({'error':message},status=status)


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def deployments(request, request_id=None, action=None, admin=False):
    lock_admin_lifecycle()
    _, denied = (require_platform_admin if admin else require_platform_developer)(request)
    if denied is not None:
        return denied
    qs = GovernanceRequest.objects.filter(request_type='DEPLOYMENT')
    if not admin:
        qs = qs.filter(requested_by=request.user, release_id__in=release_scope(request.user).values('pk'))
    if request_id is None:
        if request.method != 'GET': return error('Method not allowed.',405)
        status=request.GET.get('status','ALL')
        if status!='ALL':
            if status not in GovernanceRequest.Status.values: return error('Invalid status.')
            qs=qs.filter(status=status)
        try: page=int(request.GET.get('page','1'))
        except ValueError: return error('Invalid page.')
        if not 1<=page<=100000: return error('Invalid page.')
        return JsonResponse({'total':qs.count(),'page':page,'page_size':50,'deployments':[serialize_governance_request(r) for r in qs.order_by('-pk')[(page-1)*50:page*50]]})
    r=qs.select_for_update().filter(pk=request_id).first()
    if not r: return error('Deployment not found.',404)
    if request.method=='GET' and not action:
        return JsonResponse({'deployment':serialize_governance_request(r)})
    if request.method!='POST' or not action: return error('Method not allowed.',405)
    data=read_json(request)
    if not isinstance(data,dict) or not valid_text(data.get('reason'),5000): return error('Reason required.')
    previous=r.status
    if action=='cancel':
        if r.status not in ['PENDING','APPROVED']: return error('Only open requests may be cancelled.',409)
        r.status='CANCELLED'; r.save(update_fields=['status'])
    elif action=='validate' and not admin:
        if r.status!='EXECUTED' or not r.release_id or r.execution_result!='SUCCESS': return error('Linked successful manual execution record required.',409)
        if not current_admin_approval(r.reviewed_by_id, r.requested_by_id, r.reviewed_at): return error('Current independent approval required.',409)
        if r.deployment_validation: return error('Validation already recorded.',409)
        if data.get('result') not in ['PASSED','FAILED']: return error('Invalid validation result.')
        r.deployment_validation={'result':data['result'],'recorded_by_id':request.user.pk,'recorded_at':timezone.now().isoformat(),'mode':'MANUAL_ATTESTATION','notes':data['reason'].strip()}
        r.save(update_fields=['deployment_validation'])
    else: return error('Method not allowed.',405)
    record_governance_action(r,request.user,'PLATFORM_ADMIN' if admin else 'PLATFORM_DEVELOPER',action.upper(),previous,data['reason'].strip())
    return JsonResponse({'deployment':serialize_governance_request(r)})
