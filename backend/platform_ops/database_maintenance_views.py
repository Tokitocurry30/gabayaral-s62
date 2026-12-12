"""Maintenance planning and read-only, grant-gated migration inspection. No SQL execution API."""
from django.conf import settings
from django.db import connection, transaction, IntegrityError, DatabaseError
from django.db.migrations.executor import MigrationExecutor
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_GET
from accounts.views import read_json
from .permissions import require_platform_admin, require_platform_developer
from .admin_revocation_service import lock_admin_lifecycle
from .access_service import ENVIRONMENTS, PRIORITIES, has_scoped_access, active_role
from .governance_service import valid_text
from .models import IntegrationRecord, TechnicalMaintenanceRequest, TechnicalMaintenanceHistory, PlatformRoleHistory


def error(message, status=400):
    return JsonResponse({'error':message}, status=status)


def page_of(request, qs, serializer, key):
    try:
        page = int(request.GET.get('page','1'))
    except ValueError:
        return error('Invalid page.')
    if not 1 <= page <= 100000:
        return error('Invalid page.')
    return JsonResponse({'total':qs.count(),'page':page,'page_size':50,key:[serializer(x) for x in qs.order_by('-pk')[(page-1)*50:page*50]]})


def integration_data(x):
    return {'id':x.pk,'reference':x.reference,'name':x.name,'purpose':x.purpose,'availability':x.availability,'status':x.status,'source':'MANUAL_OBSERVATION','created_at':x.created_at.isoformat()}


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def integrations(request, admin=False):
    lock_admin_lifecycle()
    _, denied = (require_platform_admin if admin else require_platform_developer)(request)
    if denied is not None: return denied
    if request.method == 'GET':
        qs = IntegrationRecord.objects.all()
        status = request.GET.get('status','ALL')
        if status not in ('ALL','UNKNOWN','OPERATIONAL','DEGRADED','FAILED'): return error('Invalid status.')
        if status != 'ALL': qs = qs.filter(status=status)
        if request.GET.get('search'): qs = qs.filter(name__icontains=request.GET['search'][:150])
        return page_of(request,qs,integration_data,'integrations')
    if not admin: return error('Administrator required.',403)
    data = read_json(request)
    if not isinstance(data,dict) or not all(valid_text(data.get(k),n) for k,n in [('reference',100),('name',150),('purpose',500)]): return error('Reference, name and purpose required.')
    availability, status = data.get('availability','UNKNOWN'), data.get('status','UNKNOWN')
    if availability not in ('UNKNOWN','AVAILABLE','UNAVAILABLE') or status not in ('UNKNOWN','OPERATIONAL','DEGRADED','FAILED'): return error('Invalid observation.')
    if status == 'OPERATIONAL' and availability != 'AVAILABLE': return error('Operational observation requires available integration.')
    try:
        with transaction.atomic():
            x=IntegrationRecord.objects.create(reference=data['reference'].strip(),name=data['name'].strip(),purpose=data['purpose'].strip(),availability=availability,status=status,recorded_by=request.user)
    except IntegrityError: return error('Reference already exists.',409)
    return JsonResponse({'integration':integration_data(x)},status=201)


def scope(user, admin):
    qs=TechnicalMaintenanceRequest.objects.all()
    if admin: return qs
    qs=qs.filter(requested_by=user)
    latest=PlatformRoleHistory.objects.filter(assignment__user=user,assignment__role='PLATFORM_DEVELOPER',action='REACTIVATE').order_by('-created_at','-pk').first()
    return qs.filter(created_at__gt=latest.created_at) if latest else qs


def maintenance_data(x):
    return {'id':x.pk,'maintenance_type':x.maintenance_type,'environment':x.environment,'priority':x.priority,'integration_id':x.integration_id,'migration_reference':x.migration_reference,'access_requirement':x.access_requirement,'description':x.description,'safeguards':x.safeguards,'requested_by_id':x.requested_by_id,'reviewed_by_id':x.reviewed_by_id,'status':x.status,'created_at':x.created_at.isoformat(),'execution_available':False,'approval_scope':'PLAN_ONLY'}


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def maintenance(request, maintenance_id=None, action=None, admin=False):
    lock_admin_lifecycle()
    _, denied=(require_platform_admin if admin else require_platform_developer)(request)
    if denied is not None: return denied
    qs=scope(request.user,admin)
    if maintenance_id is None:
        if request.method=='GET':
            status=request.GET.get('status','ALL')
            if status not in ('ALL','PENDING','APPROVED','REJECTED','CANCELLED'): return error('Invalid status.')
            if status!='ALL': qs=qs.filter(status=status)
            return page_of(request,qs,maintenance_data,'maintenance_requests')
        if admin: return error('Method not allowed.',405)
        data=read_json(request)
        if not isinstance(data,dict): return error('JSON object required.')
        kind,env,priority=data.get('maintenance_type'),data.get('environment'),data.get('priority')
        if kind not in ('DATABASE','INTEGRATION','MIGRATION') or not isinstance(env,str) or env not in ENVIRONMENTS or not isinstance(priority,str) or priority not in PRIORITIES: return error('Invalid maintenance type, environment or priority.')
        if not all(valid_text(data.get(k),n) for k,n in [('access_requirement',500),('description',5000),('safeguards',5000)]): return error('Access requirement, description and safeguards required.')
        integration_id=data.get('integration_id'); ref=data.get('migration_reference','')
        if not isinstance(ref,str) or len(ref.strip())>120: return error('Invalid migration reference.')
        if kind=='MIGRATION' and not ref.strip(): return error('Migration reference required.')
        if kind=='INTEGRATION':
            if type(integration_id) is not int or not IntegrationRecord.objects.filter(pk=integration_id).exists(): return error('Valid integration required.')
        elif integration_id is not None: return error('Integration only allowed for integration maintenance.')
        x=TechnicalMaintenanceRequest.objects.create(maintenance_type=kind,environment=env,priority=priority,integration_id=integration_id,migration_reference=ref.strip(),access_requirement=data['access_requirement'].strip(),description=data['description'].strip(),safeguards=data['safeguards'].strip(),requested_by=request.user)
        TechnicalMaintenanceHistory.objects.create(maintenance=x,actor=request.user,action='REQUEST',reason='Maintenance plan submitted.')
        return JsonResponse({'maintenance':maintenance_data(x)},status=201)
    x=qs.select_for_update().filter(pk=maintenance_id).first()
    if not x: return error('Maintenance request not found.',404)
    if request.method=='GET' and action is None:
        return JsonResponse({'maintenance':maintenance_data(x),'history':list(x.history.order_by('pk').values('action','actor_id','reason','created_at'))})
    if request.method!='POST': return error('Method not allowed.',405)
    data=read_json(request)
    if not isinstance(data,dict) or not valid_text(data.get('reason'),5000): return error('Reason required.')
    if action=='review' and admin:
        if x.requested_by_id==request.user.pk: return error('Independent review required.',403)
        if x.status!='PENDING' or not active_role(x.requested_by_id,'PLATFORM_DEVELOPER') or not scope(x.requested_by,False).filter(pk=x.pk).exists(): return error('Current pending request required.',409)
        if data.get('decision') not in ('APPROVE','REJECT'): return error('Invalid decision.')
        x.status='APPROVED' if data['decision']=='APPROVE' else 'REJECTED'; x.reviewed_by=request.user
    elif action=='cancel':
        if x.status not in ('PENDING','APPROVED'): return error('Open request required.',409)
        x.status='CANCELLED'
    else: return error('Method not allowed.',405)
    x.save(update_fields=['status','reviewed_by'])
    TechnicalMaintenanceHistory.objects.create(maintenance=x,actor=request.user,action=x.status,reason=data['reason'].strip())
    return JsonResponse({'maintenance':maintenance_data(x)})


@never_cache
@require_GET
@transaction.atomic
def migration_status(request, admin=False):
    lock_admin_lifecycle()
    _, denied=(require_platform_admin if admin else require_platform_developer)(request)
    if denied is not None: return denied
    environment=getattr(settings,'GABAYARAL_ENVIRONMENT',None)
    if environment not in ENVIRONMENTS: return error('Server environment not configured.',503)
    if not admin and not has_scoped_access(request.user,resource='DATABASE_MIGRATION_STATUS',environment=environment,permission='READ'): return error('Active matching access grant required.',403)
    try:
        executor=MigrationExecutor(connection)
        plan=executor.migration_plan(executor.loader.graph.leaf_nodes())
        applied=executor.loader.applied_migrations
        migrations=[{'app':app,'name':name,'status':'APPLIED' if (app,name) in applied else 'PENDING'} for app,name in sorted(executor.loader.disk_migrations)]
    except Exception:
        # Never return connection settings or exception details to the client.
        return error('Migration inspection unavailable.',503)
    return JsonResponse({'environment':environment,'source':'DJANGO_MIGRATION_RECORDER','pending_operations':len(plan),'migrations':migrations,'execution_available':False})
