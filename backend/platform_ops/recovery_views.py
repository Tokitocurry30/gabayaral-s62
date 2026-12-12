"""SH-05 coordination only. No provider adapter, restore commands or credentials."""
from django.db import transaction, IntegrityError
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from .models import BackupRecord, RecoveryRecord, RecoveryHistory, TechnicalIssue
from .permissions import require_platform_admin, require_platform_developer
from .access_service import active_role, ENVIRONMENTS
from .admin_revocation_service import lock_admin_lifecycle
from .maintenance_views import data_from, text, fail


def serialize(r):
    return {**{k:getattr(r,k) for k in ('id','backup_id','concern','environment','priority','assigned_to_id','status','plan','integrity_validation_plan','authorized_by_id','execution_reference','validation')},
            'authorized_at':r.authorized_at.isoformat() if r.authorized_at else None,
            'created_at':r.created_at.isoformat(), 'execution_enabled':False}


def record(r, user, role, action, previous, reason):
    RecoveryHistory.objects.create(recovery=r, actor=user, actor_role=role, action=action, previous_status=previous,new_status=r.status,reason=reason,snapshot=serialize(r))


def page(request, qs, key, serializer):
    try:
        p=int(request.GET.get('page','1'))
        if not 1 <= p <= 1000000: raise ValueError
    except ValueError: return fail('Invalid page.')
    return JsonResponse({'total':qs.count(),'page':p,'page_size':50,key:[serializer(r) for r in qs.order_by('-created_at','-pk')[(p-1)*50:p*50]],'provider_status':'NOT_CONNECTED','live_backup_status':'UNKNOWN','execution_enabled':False})


def backup_json(b):
    return dict(id=b.pk,reference=b.reference,environment=b.environment,outcome=b.outcome,observed_at=b.observed_at.isoformat(),evidence_reference=b.evidence_reference,verification='ADMIN_REPORTED')


@never_cache
@require_http_methods(['GET','POST'])
def admin_backups(request):
    _, error=require_platform_admin(request)
    if error is not None: return error
    if request.method=='GET': return page(request,BackupRecord.objects.all(),'backups',backup_json)
    data=data_from(request)
    if data is None: return fail('Invalid JSON.')
    ref=text(data,'reference',120); evidence=text(data,'evidence_reference',255)
    env=data.get('environment'); outcome=data.get('outcome')
    try:
        observed=parse_datetime(data['observed_at']) if isinstance(data.get('observed_at'),str) else None
    except (ValueError,OverflowError): observed=None
    if not ref or not evidence or not isinstance(env,str) or env not in ENVIRONMENTS or outcome not in ('SUCCESS','FAILED') or not observed or timezone.is_naive(observed) or observed>timezone.now(): return fail('Invalid backup observation.')
    try:
        with transaction.atomic():
            b=BackupRecord.objects.create(reference=ref,evidence_reference=evidence,environment=env,outcome=outcome,observed_at=observed,recorded_by=request.user)
    except IntegrityError: return fail('Backup reference already exists.',409)
    return JsonResponse({'backup':backup_json(b)},status=201)


@never_cache
@require_http_methods(['GET'])
def developer_backups(request):
    _,error=require_platform_developer(request)
    if error is not None: return error
    qs=BackupRecord.objects.filter(recoveryrecord__assigned_to=request.user).distinct()
    return page(request,qs,'backups',backup_json)


@never_cache
@require_http_methods(['GET','POST'])
@transaction.atomic
def admin_recovery(request):
    lock_admin_lifecycle()
    _,error=require_platform_admin(request)
    if error is not None: return error
    if request.method=='GET': return page(request,RecoveryRecord.objects.all(),'recoveries',serialize)
    data=data_from(request)
    if data is None: return fail('Invalid JSON.')
    concern=text(data,'concern',255); env=data.get('environment'); priority=data.get('priority'); assignee=data.get('assigned_to_id'); backup_id=data.get('backup_id')
    if not concern or not isinstance(env,str) or env not in ENVIRONMENTS or priority not in TechnicalIssue.Priority.values or type(assignee) is not int or not 1<=assignee<=9223372036854775807 or assignee==request.user.pk or not active_role(assignee,'PLATFORM_DEVELOPER'): return fail('Invalid recovery or assignment.')
    if backup_id is not None and (type(backup_id) is not int or not 1<=backup_id<=9223372036854775807 or not BackupRecord.objects.filter(pk=backup_id,environment=env).exists()): return fail('Invalid backup reference.')
    r=RecoveryRecord.objects.create(concern=concern,environment=env,priority=priority,assigned_to_id=assignee,backup_id=backup_id,created_by=request.user)
    record(r,request.user,'PLATFORM_ADMIN','CREATE','','Recovery investigation assigned.')
    return JsonResponse({'recovery':serialize(r)},status=201)


@never_cache
@require_http_methods(['GET'])
def developer_recovery(request):
    _,error=require_platform_developer(request)
    if error is not None: return error
    return page(request,RecoveryRecord.objects.filter(assigned_to=request.user),'recoveries',serialize)


@never_cache
@require_POST
@transaction.atomic
def recovery_plan(request,recovery_id):
    lock_admin_lifecycle()
    _,error=require_platform_developer(request)
    if error is not None: return error
    r=RecoveryRecord.objects.select_for_update().filter(pk=recovery_id,assigned_to=request.user).first()
    if r is None: return fail('Recovery not found.',404)
    if r.status not in ('ASSIGNED','REVISION_REQUIRED'): return fail('Plan cannot be edited at this stage.',409)
    data=data_from(request)
    if data is None: return fail('Invalid JSON.')
    plan=text(data,'plan',8000); validation=text(data,'integrity_validation_plan',8000)
    if not plan or not validation: return fail('Plan and validation plan required.')
    old=r.status; r.authorized_by=None; r.authorized_at=None; r.execution_reference=''; r.validation={}; r.plan=plan; r.integrity_validation_plan=validation; r.status='PLAN_SUBMITTED'; r.save()
    record(r,request.user,'PLATFORM_DEVELOPER','SUBMIT_PLAN',old,'Plan submitted.')
    return JsonResponse({'recovery':serialize(r)})


@never_cache
@require_POST
@transaction.atomic
def recovery_review(request,recovery_id):
    lock_admin_lifecycle()
    _,error=require_platform_admin(request)
    if error is not None: return error
    r=RecoveryRecord.objects.select_for_update().filter(pk=recovery_id).first()
    if r is None: return fail('Recovery not found.',404)
    if r.assigned_to_id==request.user.pk: return fail('Independent review required.',403)
    if r.status!='PLAN_SUBMITTED': return fail('Plan not awaiting review.',409)
    data=data_from(request)
    if data is None: return fail('Invalid JSON.')
    decision=data.get('decision'); reason=text(data,'reason',4000)
    if decision not in ('APPROVE','RETURN') or not reason: return fail('Decision and reason required.')
    if not active_role(r.assigned_to_id,'PLATFORM_DEVELOPER'): return fail('Assigned Developer is inactive.',409)
    old=r.status
    if decision=='APPROVE':
        r.status='PLAN_APPROVED'; r.authorized_by=request.user; r.authorized_at=timezone.now()
    else:
        r.status='REVISION_REQUIRED'; r.authorized_by=None; r.authorized_at=None
    r.save(); record(r,request.user,'PLATFORM_ADMIN',decision,old,reason)
    return JsonResponse({'recovery':serialize(r)})


@never_cache
@require_POST
def recovery_execution(request,recovery_id):
    _,error=require_platform_developer(request)
    if error is not None: return error
    if not RecoveryRecord.objects.filter(pk=recovery_id,assigned_to=request.user).exists(): return fail('Recovery not found.',404)
    return fail('No approved execution provider or procedure is configured.',409)


@never_cache
@require_http_methods(['GET'])
def recovery_detail(request,recovery_id,developer=False):
    _,error=(require_platform_developer if developer else require_platform_admin)(request)
    if error is not None: return error
    qs=RecoveryRecord.objects.all()
    if developer: qs=qs.filter(assigned_to=request.user)
    r=qs.filter(pk=recovery_id).first()
    if r is None: return fail('Recovery not found.',404)
    result={'recovery':serialize(r),'backup':backup_json(r.backup) if r.backup_id else None}
    if not developer:
        result['history']=[{'id':h.pk,'action':h.action,'previous_status':h.previous_status,'new_status':h.new_status,'reason':h.reason,'actor_id':h.actor_id,'created_at':h.created_at.isoformat()} for h in r.history.order_by('-pk')[:50]]
    return JsonResponse(result)


@never_cache
@require_POST
@transaction.atomic
def recovery_validation_review(request,recovery_id):
    lock_admin_lifecycle()
    _,error=require_platform_admin(request)
    if error is not None: return error
    r=RecoveryRecord.objects.select_for_update().filter(pk=recovery_id).first()
    if r is None: return fail('Recovery not found.',404)
    if r.assigned_to_id==request.user.pk: return fail('Independent review required.',403)
    if r.status!='VALIDATION_SUBMITTED': return fail('Validation not awaiting review.',409)
    if not active_role(r.assigned_to_id,'PLATFORM_DEVELOPER') or not r.authorized_by_id or r.authorized_by_id==r.assigned_to_id or not active_role(r.authorized_by_id,'PLATFORM_ADMIN'):
        return fail('Current independent authorization required.',409)
    data=data_from(request)
    if data is None: return fail('Invalid JSON.')
    decision=data.get('decision'); reason=text(data,'reason',4000)
    if decision not in ('ACCEPT','RETURN') or not reason: return fail('Decision and reason required.')
    if decision=='ACCEPT':
        v=r.validation
        if (r.environment!='DEVELOPMENT' or not r.backup_id or r.backup.environment!='DEVELOPMENT' or r.backup.outcome!='SUCCESS' or not isinstance(v,dict) or v.get('check')!='RESTORE_AND_MIGRATION_TABLE_ONLY' or type(v.get('migration_rows')) is not int or v['migration_rows']<=0 or not r.execution_reference.startswith('gabayaral_restore_') or v.get('scratch_database')!=r.execution_reference or r.backup.evidence_reference!='LOCALPG_SHA256:'+str(v.get('archive_sha256'))):
            return fail('Supported isolated restore evidence required.',409)
        if data.get('integrity_reviewed') is not True or not text(data,'integrity_evidence',4000): return fail('Independent integrity review and evidence required.')
        r.validation={**v,'integrity_review':{'reviewer_id':request.user.pk,'evidence':text(data,'integrity_evidence',4000),'reviewed_at':timezone.now().isoformat(),'scope':'LOCAL_REHEARSAL_ONLY'}}
        r.status='CLOSED'
    else:
        # Preserve the submitted evidence in history before clearing current authorization.
        record(r,request.user,'PLATFORM_ADMIN','RETURN_EVIDENCE',r.status,reason)
        r.status='REVISION_REQUIRED'; r.authorized_by=None; r.authorized_at=None; r.execution_reference=''; r.validation={}
    r.save()
    record(r,request.user,'PLATFORM_ADMIN','VALIDATION_'+decision,'VALIDATION_SUBMITTED',reason)
    return JsonResponse({'recovery':serialize(r)})
