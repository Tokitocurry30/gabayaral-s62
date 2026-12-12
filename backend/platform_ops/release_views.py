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
from .models import CodeChange, ReleaseCandidate, ReleaseHistory, PlatformRoleHistory
from .qa_views import TYPES, scope as qa_scope
from .governance_service import valid_text


def err(message, status=400):
    return JsonResponse({'error': message}, status=status)


def release_scope(user, admin=False):
    qs = ReleaseCandidate.objects.all()
    if admin:
        return qs
    qs = qs.filter(owner=user)
    latest = PlatformRoleHistory.objects.filter(assignment__user=user, assignment__role='PLATFORM_DEVELOPER', action='REACTIVATE').order_by('-created_at','-pk').first()
    if latest:
        qs = qs.filter(created_at__gt=latest.created_at)
    return qs


def active_developer(user_id):
    return PlatformRoleAssignment.objects.filter(user_id=user_id, user__is_active=True, role='PLATFORM_DEVELOPER', is_active=True).exists()


def qa_evidence(change, environment):
    if change.status != 'ACCEPTED' or not change.reviewer_id or change.reviewer_id == change.owner_id:
        return []
    if not active_developer(change.owner_id) or not active_developer(change.reviewer_id):
        return []
    review = change.history.filter(action='REVIEW', revision=change.revision, actor_id=change.reviewer_id).order_by('-pk').first()
    if not review or review.snapshot.get('review_status') != 'ACCEPTED':
        return []
    if PlatformRoleHistory.objects.filter(assignment__user_id__in=[change.owner_id,change.reviewer_id], assignment__role='PLATFORM_DEVELOPER', action='REACTIVATE', created_at__gte=review.created_at).exists():
        return []
    evidence = []
    for kind in TYPES:
        test = change.tests.filter(revision=change.revision, environment=environment, test_type=kind).order_by('-pk').first()
        if not test or test.result != 'PASSED' or test.created_at < review.created_at:
            return []
        evidence.append(test)
    return evidence


def current_validation(release):
    if release.status == 'WITHDRAWN':
        return 'WITHDRAWN'
    change = release.change
    if change.revision != release.change_revision or change.reviewer_id != release.reviewed_by_id:
        return 'STALE'
    evidence = qa_evidence(change, release.validation_environment)
    if not evidence or {t.pk for t in evidence} != set(release.evidence.values_list('pk', flat=True)):
        return 'STALE'
    return 'VALIDATED'


def deployment_authorized(r):
    if current_validation(r) != 'VALIDATED' or not release_scope(r.owner).filter(pk=r.pk).exists():
        return False
    return r.deployment_requests.filter(status='APPROVED', reviewed_by__is_active=True, reviewed_by__platform_role_assignments__role='PLATFORM_ADMIN', reviewed_by__platform_role_assignments__is_active=True).exclude(reviewed_by_id=r.owner_id).exists()


def serialize(r):
    return {'id':r.pk,'reference':r.reference,'version':r.version,'owner_id':r.owner_id,'change_id':r.change_id,'change_revision':r.change_revision,'reviewed_by_id':r.reviewed_by_id,'target_environment':r.target_environment,'validation_environment':r.validation_environment,'validation_state':current_validation(r),'rollback_plan_state':'DOCUMENTED','status':r.status,'description':r.description,'testing_summary':r.testing_summary,'deployment_plan':r.deployment_plan,'rollback_plan':r.rollback_plan,'qa_record_ids':list(r.evidence.order_by('pk').values_list('pk',flat=True)),'created_at':r.created_at.isoformat(),'deployment_authorized':deployment_authorized(r)}


def history(r, request, action, reason):
    ReleaseHistory.objects.create(release=r,actor=request.user,action=action,reason=reason,snapshot=serialize(r))


def authorize(request, admin):
    lock_admin_lifecycle()
    return (require_platform_admin if admin else require_platform_developer)(request)[1]


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def releases(request, admin=False):
    error = authorize(request, admin)
    if error is not None: return error
    qs = release_scope(request.user, admin)
    if request.method == 'GET':
        status = request.GET.get('status','ALL')
        search = request.GET.get('search','').strip()
        try: page = int(request.GET.get('page','1'))
        except ValueError: return err('Invalid page.')
        if status not in ['ALL','PREPARED','WITHDRAWN'] or len(search)>255 or not 1<=page<=100000:
            return err('Invalid filter.')
        summary = {'release_candidates':qs.filter(status='PREPARED').count(),'withdrawn':qs.filter(status='WITHDRAWN').count(),'awaiting_authorization':None,'approved':None,'under_validation':None}
        if status!='ALL': qs=qs.filter(status=status)
        if search: qs=qs.filter(Q(reference__icontains=search)|Q(version__icontains=search)|Q(description__icontains=search))
        return JsonResponse({'summary':summary,'total':qs.count(),'page':page,'page_size':50,'releases':[serialize(r) for r in qs.select_related('change').order_by('-pk')[(page-1)*50:page*50]]})
    if admin: return err('Developer preparation only.',405)
    data=read_json(request)
    fields={'reference':120,'version':100,'description':10000,'testing_summary':10000,'deployment_plan':10000,'rollback_plan':10000}
    if not isinstance(data,dict) or set(data)!=set(fields)|{'change_id','target_environment','validation_environment'} or not all(valid_text(data.get(k),n) for k,n in fields.items()):
        return err('Complete release fields required.')
    if type(data['change_id']) is not int or data['change_id']<=0 or data['target_environment'] not in ['TESTING','STAGING','PRODUCTION'] or data['validation_environment'] not in ['TESTING','STAGING']:
        return err('Invalid change or environment.')
    if data['target_environment']=='PRODUCTION' and data['validation_environment']!='STAGING':
        return err('Production candidates require staging validation.',409)
    change=qa_scope(request,False).select_for_update().filter(pk=data['change_id'],owner=request.user).first()
    if not change: return err('Change not found.',404)
    evidence=qa_evidence(change,data['validation_environment'])
    if not evidence: return err('Independent review and current passing QA required.',409)
    try:
        with transaction.atomic():
            r=ReleaseCandidate.objects.create(owner=request.user,change=change,change_revision=change.revision,reviewed_by_id=change.reviewer_id,target_environment=data['target_environment'],validation_environment=data['validation_environment'],**{k:data[k].strip() for k in fields})
            r.evidence.set(evidence)
            history(r,request,'PREPARE','Candidate prepared; deployment not authorized.')
    except IntegrityError: return err('Duplicate reference or version.',409)
    return JsonResponse({'release':serialize(r)},status=201)


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def release_detail(request, release_id, admin=False, withdraw=False):
    error=authorize(request,admin)
    if error is not None: return error
    r=release_scope(request.user,admin).select_for_update().filter(pk=release_id).first()
    if not r: return err('Release not found.',404)
    if request.method=='GET' and not withdraw:
        return JsonResponse({'release':serialize(r),'history':list(r.history.order_by('-pk').values('id','actor_id','action','reason','snapshot','created_at')[:100])})
    if request.method!='POST' or not withdraw or admin: return err('Method not allowed.',405)
    data=read_json(request)
    if not isinstance(data,dict) or set(data)!={'reason'} or not valid_text(data.get('reason'),4000): return err('Reason required.')
    if r.status!='PREPARED': return err('Candidate already withdrawn.',409)
    if r.deployment_requests.filter(status__in=['PENDING','APPROVED','EXECUTED']).exists(): return err('Candidate has an outstanding or executed deployment record.',409)
    r.status='WITHDRAWN'; r.save(update_fields=['status'])
    history(r,request,'WITHDRAW',data['reason'].strip())
    return JsonResponse({'release':serialize(r)})
