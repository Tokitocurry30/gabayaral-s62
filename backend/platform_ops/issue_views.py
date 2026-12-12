from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.utils.timezone import is_aware, now
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST, require_GET
from accounts.models import PlatformRoleAssignment
from accounts.views import read_json
from .permissions import require_platform_admin, require_platform_developer
from .models import TechnicalIssue, TechnicalIssueHistory, PlatformRoleHistory
from .governance_service import valid_text, serialize_issue
from .admin_revocation_service import lock_admin_lifecycle


def error_response(message, status=400):
    return JsonResponse({'error': message}, status=status)


def issue_access(request):
    assignment, error = require_platform_admin(request)
    if error is None:
        return assignment, True, None
    assignment, error = require_platform_developer(request)
    return assignment, False, error


def scoped(request, admin):
    qs = TechnicalIssue.objects.all()
    if admin: return qs
    qs = qs.filter(assigned_to=request.user)
    latest = PlatformRoleHistory.objects.filter(assignment__user=request.user, assignment__role="PLATFORM_DEVELOPER", action="REACTIVATE").order_by("-created_at", "-pk").first()
    if latest: qs = qs.filter(assigned_at__gt=latest.created_at)
    return qs


def serialize(issue):
    return {**serialize_issue(issue), 'reference': f'ISS-{issue.pk}',
            'assigned_to_id': issue.assigned_to_id, 'component': issue.component,
            'external_reference': issue.external_reference, 'reproduction_steps': issue.reproduction_steps,
            'findings': issue.findings, 'due_at': issue.due_at.isoformat() if issue.due_at else None}


def history(issue, user, action, reason, previous_status, previous_assignee, previous_findings=''):
    TechnicalIssueHistory.objects.create(issue=issue, actor=user, action=action, reason=reason,
        previous_status=previous_status, new_status=issue.status, previous_assignee_id=previous_assignee,
        new_assignee_id=issue.assigned_to_id, previous_findings=previous_findings, new_findings=issue.findings)


def lock_access(request):
    lock_admin_lifecycle()
    return issue_access(request)


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def technical_issues(request):
    _, admin, error = lock_access(request)
    if error is not None:
        return error
    records = scoped(request, admin)
    if request.method == 'GET':
        summary = {'total_issues': records.count(), 'in_progress': records.filter(status='IN_PROGRESS').count(),
                   'blocked': records.filter(status='BLOCKED').count(), 'completed': records.filter(status__in=['RESOLVED','CLOSED']).count()}
        status = request.GET.get('status','ALL'); priority = request.GET.get('priority','ALL')
        if status not in ['ALL',*TechnicalIssue.Status.values] or priority not in ['ALL',*TechnicalIssue.Priority.values]:
            return error_response('Invalid filter.')
        if status != 'ALL': records = records.filter(status=status)
        if priority != 'ALL': records = records.filter(priority=priority)
        search = request.GET.get('search','').strip()
        if len(search)>255: return error_response('Search too long.')
        if search:
            condition = Q(title__icontains=search)|Q(component__icontains=search)|Q(external_reference__icontains=search)
            ref = search.removeprefix('ISS-')
            if ref.isascii() and ref.isdigit() and len(ref)<19: condition |= Q(pk=int(ref))
            records = records.filter(condition)
        try: page = int(request.GET.get('page','1'))
        except ValueError: return error_response('Invalid page.')
        if not 1<=page<=100000: return error_response('Invalid page.')
        return JsonResponse({'total_issues':records.count(),'summary':summary,'page':page,'page_size':50,
                             'issues':[serialize(i) for i in records.select_related('reported_by')[(page-1)*50:page*50]]})
    data = read_json(request)
    if not isinstance(data,dict): return error_response('Invalid JSON request.')
    if set(data)-{'title','description','priority','component','external_reference','reproduction_steps'}: return error_response('Unsupported fields.')
    for field,limit in [('title',255),('description',10000)]:
        if not valid_text(data.get(field),limit): return error_response(f'Valid {field} required.')
    priority=data.get('priority','MEDIUM')
    if priority not in TechnicalIssue.Priority.values: return error_response('Invalid priority.')
    extras={}
    for field,limit in [('component',120),('external_reference',255),('reproduction_steps',10000)]:
        value=data.get(field,'')
        if not isinstance(value,str) or len(value)>limit: return error_response(f'Invalid {field}.')
        extras[field]=value.strip()
    issue=TechnicalIssue.objects.create(reported_by=request.user,title=data['title'].strip(),description=data['description'].strip(),priority=priority,**extras)
    history(issue,request.user,'CREATE','Technical issue created.','',None)
    return JsonResponse({'message':'Technical issue created; awaiting triage.','issue':serialize(issue)},status=201)


@never_cache
@require_GET
@transaction.atomic
def issue_detail(request,issue_id):
    _,admin,error=lock_access(request)
    if error is not None: return error
    issue=scoped(request,admin).filter(pk=issue_id).first()
    if not issue: return error_response('Issue not found.',404)
    return JsonResponse({'issue':serialize(issue)})


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def assign_issue(request,issue_id):
    lock_admin_lifecycle()
    _,error=require_platform_admin(request)
    if error is not None: return error
    data=read_json(request)
    if not isinstance(data,dict) or set(data)-{'developer_id','reason','due_at'} or not valid_text(data.get('reason'),5000): return error_response('Valid assignment and reason required.')
    uid=data.get('developer_id')
    if type(uid) is not int or not 0<uid<2**63: return error_response('Invalid developer ID.')
    if not PlatformRoleAssignment.objects.filter(user_id=uid,user__is_active=True,role='PLATFORM_DEVELOPER',is_active=True).exists(): return error_response('Active Developer required.',409)
    issue=TechnicalIssue.objects.select_for_update().filter(pk=issue_id).first()
    if not issue: return error_response('Issue not found.',404)
    if issue.status in ('RESOLVED','CLOSED'): return error_response('Reopen issue before assignment.',409)
    due=issue.due_at
    if 'due_at' in data:
        raw=data['due_at']
        try: due=parse_datetime(raw) if isinstance(raw,str) else None
        except ValueError: return error_response('Invalid due date.')
        if raw is not None and (due is None or not is_aware(due)): return error_response('Timezone-aware due date required.')
    previous=issue.assigned_to_id
    issue.assigned_to_id=uid; issue.due_at=due; issue.assigned_at=now()
    issue.save(update_fields=['assigned_to','due_at','assigned_at','updated_at'])
    history(issue,request.user,'ASSIGN',data['reason'].strip(),issue.status,previous,issue.findings)
    return JsonResponse({'issue':serialize(issue)})


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def update_technical_issue(request,issue_id):
    _,admin,error=lock_access(request)
    if error is not None: return error
    data=read_json(request)
    if not isinstance(data,dict) or set(data)-{'status','reason','findings'} or not valid_text(data.get('reason'),5000): return error_response('Valid reason required.')
    issue=scoped(request,admin).select_for_update().filter(pk=issue_id).first()
    if not issue: return error_response('Issue not found.',404)
    new=data.get('status',issue.status)
    transitions={'OPEN':['IN_PROGRESS','BLOCKED'],'IN_PROGRESS':['RESOLVED','BLOCKED'],'BLOCKED':['IN_PROGRESS'],'RESOLVED':['CLOSED','IN_PROGRESS'],'CLOSED':['OPEN']}
    if new not in TechnicalIssue.Status.values: return error_response('Invalid status.')
    if (new=='CLOSED' or issue.status=='CLOSED') and not admin: return error_response('Administrator authorization required.',403)
    if new!=issue.status and new not in transitions[issue.status]: return error_response('Invalid status transition.',409)
    if new==issue.status and 'findings' not in data: return error_response('No change requested.',409)
    if issue.status in ('CLOSED','RESOLVED') and 'findings' in data: return error_response('Reopen issue before investigation.',409)
    old_findings=issue.findings; old=issue.status
    if 'findings' in data:
        if not valid_text(data['findings'],10000): return error_response('Invalid findings.')
        issue.findings=data['findings'].strip()
    issue.status=new
    if new=='RESOLVED': issue.resolution=data['reason'].strip()
    issue.save(update_fields=['status','findings','resolution','updated_at'])
    history(issue,request.user,'STATUS_UPDATE' if old!=new else 'INVESTIGATE',data['reason'].strip(),old,issue.assigned_to_id,old_findings)
    return JsonResponse({'message':'Technical issue updated.','issue':serialize(issue)})


@never_cache
@require_GET
@transaction.atomic
def issue_history(request,issue_id):
    _,error=require_platform_admin(request)
    if error is not None: return error
    lock_admin_lifecycle()
    _,error=require_platform_admin(request)
    if error is not None: return error
    if not TechnicalIssue.objects.filter(pk=issue_id).exists(): return error_response('Issue not found.',404)
    rows=TechnicalIssueHistory.objects.filter(issue_id=issue_id).order_by('-pk')[:100]
    return JsonResponse({'history':[{'id':r.pk,'action':r.action,'actor_id':r.actor_id,'previous_status':r.previous_status,'new_status':r.new_status,'previous_assignee_id':r.previous_assignee_id,'new_assignee_id':r.new_assignee_id,'created_at':r.created_at.isoformat()} for r in rows]})
