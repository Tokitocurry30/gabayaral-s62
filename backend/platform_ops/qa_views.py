from django.db import transaction, IntegrityError
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from accounts.models import PlatformRoleAssignment
from accounts.views import read_json
from .admin_revocation_service import lock_admin_lifecycle
from .permissions import require_platform_admin, require_platform_developer
from .models import CodeChange, CodeChangeHistory, QualityAssuranceRecord, PlatformRoleHistory
from .governance_service import valid_text

TYPES = ['FUNCTIONAL','INTEGRATION','SECURITY','COMPATIBILITY']
ENVIRONMENTS = ['DEVELOPMENT','TESTING','STAGING']
RESULTS = ['PASSED','FAILED','RETEST']


def err(message, status=400):
    return JsonResponse({'error':message}, status=status)


def access(request, admin_endpoint):
    lock_admin_lifecycle()
    return (require_platform_admin if admin_endpoint else require_platform_developer)(request)[1]


def scope(request, admin_endpoint):
    qs = CodeChange.objects.all()
    if admin_endpoint:
        return qs
    latest = PlatformRoleHistory.objects.filter(assignment__user=request.user, assignment__role='PLATFORM_DEVELOPER',action='REACTIVATE').order_by('-created_at','-pk').first()
    qs = qs.filter(Q(owner=request.user)|Q(reviewer=request.user))
    if latest:
        qs = qs.filter(created_at__gt=latest.created_at)
    return qs


def ready(change):
    # A single environment must have current-revision passing results for all required checks.
    if change.status != 'ACCEPTED': return False
    for environment in ['TESTING','STAGING']:
        if all(change.tests.filter(revision=change.revision,environment=environment,test_type=t).order_by('-pk').values_list('result',flat=True).first()=='PASSED' for t in TYPES):
            return True
    return False


def serialize(c):
    return {'id':c.pk,'reference':c.reference,'description':c.description,'component':c.component,'owner_id':c.owner_id,'reviewer_id':c.reviewer_id,'review_status':c.status,'revision':c.revision,'qa_ready':ready(c),'created_at':c.created_at.isoformat()}


def history(c, request, action, reason):
    CodeChangeHistory.objects.create(change=c,actor=request.user,action=action,revision=c.revision,snapshot=serialize(c),reason=reason)


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def changes(request, admin_endpoint=False):
    error=access(request,admin_endpoint)
    if error is not None: return error
    qs=scope(request,admin_endpoint)
    if request.method=='GET':
        tests=QualityAssuranceRecord.objects.filter(change__in=qs)
        summary={'code_changes':qs.count(),'under_review':qs.filter(status='UNDER_REVIEW').count(),'tests_passed':tests.filter(result='PASSED').count(),'failed_checks':tests.filter(result='FAILED').count()}
        status=request.GET.get('status','ALL'); search=request.GET.get('search','').strip()
        if status not in ['ALL','DRAFT','UNDER_REVIEW','RETURNED','ACCEPTED'] or len(search)>255: return err('Invalid filter.')
        if status!='ALL': qs=qs.filter(status=status)
        if search: qs=qs.filter(Q(reference__icontains=search)|Q(description__icontains=search)|Q(component__icontains=search))
        try: page=int(request.GET.get('page','1'))
        except ValueError: return err('Invalid page.')
        if not 1<=page<=100000: return err('Invalid page.')
        return JsonResponse({'summary':summary,'total':qs.count(),'page':page,'page_size':50,'code_changes':[serialize(c) for c in qs.order_by('-pk')[(page-1)*50:page*50]]})
    if admin_endpoint: return err('Developer creation only.',405)
    data=read_json(request)
    if not isinstance(data,dict) or set(data)!={'reference','description','component'} or not all(valid_text(data.get(k),n) for k,n in [('reference',120),('description',10000),('component',120)]): return err('Valid reference, description and component required.')
    try:
        with transaction.atomic():
            c=CodeChange.objects.create(owner=request.user,**{k:v.strip() for k,v in data.items()})
    except IntegrityError: return err('Duplicate change reference.',409)
    history(c,request,'CREATE','Code change created.')
    return JsonResponse({'code_change':serialize(c)},status=201)


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def change_action(request, change_id, action='detail', admin_endpoint=False):
    error=access(request,admin_endpoint)
    if error is not None: return error
    c=scope(request,admin_endpoint).select_for_update().filter(pk=change_id).first()
    if c is None: return err('Change not found.',404)
    if request.method=='GET':
        if action!='detail': return err('Method not allowed.',405)
        return JsonResponse({'code_change':serialize(c),'tests':list(c.tests.order_by('-pk').values('id','revision','actor_id','test_type','result','environment','findings','created_at')[:100]),'history':list(c.history.order_by('-pk').values('id','revision','actor_id','action','reason','snapshot','created_at')[:100])})
    data=read_json(request)
    if not isinstance(data,dict): return err('Invalid JSON.')
    owner=c.owner_id==request.user.pk
    if action=='assign' and admin_endpoint:
        reviewer=data.get('reviewer_id')
        if type(reviewer) is not int or reviewer<=0 or reviewer==c.owner_id or not PlatformRoleAssignment.objects.filter(user_id=reviewer,user__is_active=True,is_active=True,role='PLATFORM_DEVELOPER').exists(): return err('Independent active Developer required.')
        if c.status!='UNDER_REVIEW': return err('Change must be under review.',409)
        c.reviewer_id=reviewer
    elif action=='submit' and not admin_endpoint and owner:
        if c.status!='DRAFT': return err('Change must be draft.',409)
        c.status='UNDER_REVIEW'
    elif action=='review' and not admin_endpoint and not owner and c.reviewer_id==request.user.pk:
        if c.status!='UNDER_REVIEW': return err('Change must be under review.',409)
        if data.get('decision') not in ['ACCEPT','RETURN'] or not valid_text(data.get('reason'),4000): return err('Decision and reason required.')
        c.status='ACCEPTED' if data['decision']=='ACCEPT' else 'RETURNED'
    elif action=='revise' and not admin_endpoint and owner:
        if c.status not in ['RETURNED','ACCEPTED']: return err('Change cannot be revised now.',409)
        if not valid_text(data.get('description'),10000): return err('Description required.')
        c.description=data['description'].strip(); c.revision+=1; c.status='DRAFT'; c.reviewer=None
    elif action=='tests' and not admin_endpoint and (owner or c.reviewer_id==request.user.pk):
        if c.status!='ACCEPTED': return err('Independent review must be accepted first.',409)
        if data.get('test_type') not in TYPES or data.get('result') not in RESULTS or data.get('environment') not in ENVIRONMENTS or not valid_text(data.get('findings'),10000): return err('Invalid test report.')
        QualityAssuranceRecord.objects.create(change=c,revision=c.revision,actor=request.user,**{k:data[k] for k in ['test_type','result','environment','findings']})
        history(c,request,'RECORD_TEST','Manual test report recorded.')
        return JsonResponse({'code_change':serialize(c)},status=201)
    else: return err('Operation not authorized.',403)
    c.save()
    history(c,request,action.upper(),data.get('reason','Workflow action recorded.') if valid_text(data.get('reason'),4000) else 'Workflow action recorded.')
    return JsonResponse({'code_change':serialize(c)})
