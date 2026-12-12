from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from accounts.views import read_json
from .admin_revocation_service import lock_admin_lifecycle
from .permissions import require_platform_admin, require_platform_developer
from .models import GovernanceRequest, RollbackRecord, RollbackHistory
from .release_views import release_scope
from .access_service import active_role
from .approval_freshness import current_admin_approval
from .governance_service import valid_text


def error(message, status=400):
    return JsonResponse({'error':message}, status=status)


def serialize(r):
    return {'id':r.pk,'deployment_id':r.deployment_id,'requested_by_id':r.requested_by_id,'reviewed_by_id':r.reviewed_by_id,'status':r.status,'reason':r.reason,'plan':r.plan,'created_at':r.created_at.isoformat(),'execution_mode':'MANUAL_ATTESTATION'}


def record(r, actor, action, notes):
    RollbackHistory.objects.create(rollback=r,actor=actor,action=action,notes=notes)


def rollback_approval_current(r):
    approval = r.history.filter(action='REVIEW:APPROVED', actor_id=r.reviewed_by_id).order_by('-pk').first()
    return current_admin_approval(r.reviewed_by_id, r.requested_by_id, approval.created_at if approval else None)


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def rollbacks(request, rollback_id=None, action=None, admin=False):
    lock_admin_lifecycle()
    _, denied = (require_platform_admin if admin else require_platform_developer)(request)
    if denied is not None: return denied
    qs=RollbackRecord.objects.all()
    scope=release_scope(request.user)
    if not admin:
        qs=qs.filter(requested_by=request.user,deployment__release_id__in=scope.values('pk'))
    if rollback_id is None:
        if request.method=='GET':
            try: page=int(request.GET.get('page','1'))
            except ValueError: return error('Invalid page.')
            if not 1<=page<=100000: return error('Invalid page.')
            return JsonResponse({'total':qs.count(),'page':page,'page_size':50,'rollbacks':[serialize(r) for r in qs.order_by('-pk')[(page-1)*50:page*50]]})
        if admin: return error('Method not allowed.',405)
        data=read_json(request)
        if not isinstance(data,dict) or type(data.get('deployment_id')) is not int or not valid_text(data.get('reason'),5000) or not valid_text(data.get('plan'),5000): return error('Deployment ID, reason and plan required.')
        d=GovernanceRequest.objects.select_for_update().filter(pk=data['deployment_id'],request_type='DEPLOYMENT',requested_by=request.user,release_id__in=scope.values('pk')).first()
        if not d: return error('Deployment not found.',404)
        if d.status!='EXECUTED' or not (d.execution_result=='FAILED' or d.deployment_validation.get('result')=='FAILED'): return error('Recorded failed deployment or validation required.',409)
        if RollbackRecord.objects.filter(deployment=d,status__in=['PENDING','APPROVED','RESULT_RECORDED','VALIDATED']).exists(): return error('Rollback already exists.',409)
        r=RollbackRecord.objects.create(deployment=d,requested_by=request.user,reason=data['reason'].strip(),plan=data['plan'].strip())
        record(r,request.user,'REQUEST',r.reason)
        return JsonResponse({'rollback':serialize(r)},status=201)
    r=qs.select_for_update().filter(pk=rollback_id).first()
    if not r: return error('Rollback not found.',404)
    if request.method=='GET' and not action:
        return JsonResponse({'rollback':serialize(r),'history':list(r.history.order_by('pk').values('action','actor_id','notes','created_at'))})
    if request.method!='POST': return error('Method not allowed.',405)
    data=read_json(request)
    if not isinstance(data,dict) or not valid_text(data.get('reason'),5000): return error('Reason required.')
    if action=='review' and admin:
        if r.requested_by_id==request.user.pk: return error('Independent approval required.',403)
        if r.status!='PENDING': return error('Pending rollback required.',409)
        if not active_role(r.requested_by_id,'PLATFORM_DEVELOPER') or not release_scope(r.requested_by).filter(pk=r.deployment.release_id).exists(): return error('Developer authorization stale.',409)
        if data.get('decision') not in ['APPROVE','REJECT']: return error('Invalid decision.')
        r.status='APPROVED' if data['decision']=='APPROVE' else 'REJECTED'; r.reviewed_by=request.user
    elif action=='result' and not admin:
        if r.status!='APPROVED' or not rollback_approval_current(r): return error('Current independent approval required.',409)
        if data.get('confirm_manual_result') is not True or data.get('result') not in ['SUCCESS','FAILED']: return error('Manual result confirmation required.')
        r.status='RESULT_RECORDED' if data['result']=='SUCCESS' else 'FAILED'
    elif action=='validate' and not admin:
        if r.status!='RESULT_RECORDED': return error('Successful recorded result required.',409)
        if not rollback_approval_current(r): return error('Current independent approval required.',409)
        if data.get('result') not in ['PASSED','FAILED']: return error('Invalid result.')
        r.status='VALIDATED' if data['result']=='PASSED' else 'FAILED'
    elif action=='cancel':
        if r.status not in ['PENDING','APPROVED']: return error('Open rollback required.',409)
        r.status='CANCELLED'
    else: return error('Method not allowed.',405)
    r.save(update_fields=['status','reviewed_by'])
    record(r,request.user,action.upper()+':'+r.status,data['reason'].strip())
    return JsonResponse({'rollback':serialize(r)})
