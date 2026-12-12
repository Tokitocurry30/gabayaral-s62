"""SH-03 restricted case coordination. No execution or raw evidence access."""
import json
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from .models import SecurityIncident, IncidentHistory, PlatformRoleHistory
from .admin_revocation_service import lock_admin_lifecycle
from .permissions import require_platform_admin, require_platform_developer
from .access_service import active_role

SEVERITIES = ('LOW','MEDIUM','HIGH','CRITICAL')

def fail(message, status=400):
    return JsonResponse({'error': message}, status=status)

def body(request):
    try:
        data = json.loads(request.body)
        return data if isinstance(data, dict) else {}
    except (ValueError, UnicodeError):
        return {}

def value(data, key, limit=4000):
    v = data.get(key)
    return v.strip() if isinstance(v,str) and 0 < len(v.strip()) <= limit else None

def serialize(case, admin=False):
    data = {k:getattr(case,k) for k in ('id','title','component','severity','status','assigned_to_id','findings','risk','recommended_correction','authorization_scope','authorized_by_id','validation','validation_passed')}
    data['created_at'] = case.created_at.isoformat()
    if admin:
        data['description'] = case.description
    return data

def history(case, request, role, action, previous, reason):
    IncidentHistory.objects.create(incident=case, actor=request.user, actor_role=role, action=action, previous_status=previous, new_status=case.status, reason=reason)

def listing(request, qs, admin=False):
    status = request.GET.get('status')
    severity = request.GET.get('severity') or request.GET.get('priority')
    if status:
        if status not in dict(SecurityIncident._meta.get_field('status').choices): return fail('Invalid status.')
        qs = qs.filter(status=status)
    if severity:
        if severity not in SEVERITIES: return fail('Invalid severity.')
        qs = qs.filter(severity=severity)
    q = request.GET.get('q','')[:255]
    if q: qs = qs.filter(title__icontains=q)
    try:
        page = int(request.GET.get('page','1'))
        if not 1 <= page <= 1000000: raise ValueError
    except ValueError: return fail('Invalid page.')
    return JsonResponse({'total':qs.count(),'page':page,'page_size':50,'incidents':[serialize(c,admin) for c in qs.order_by('-created_at','-pk')[(page-1)*50:page*50]]})

@never_cache
@require_http_methods(['GET','POST'])
def admin_incidents(request):
    _, error = require_platform_admin(request)
    if error is not None: return error
    if request.method == 'GET': return listing(request,SecurityIncident.objects.all(),True)
    data = body(request)
    fields = {k:value(data,k,n) for k,n in [('title',255),('component',120),('description',4000)]}
    if not all(fields.values()) or data.get('severity') not in SEVERITIES: return fail('Invalid incident fields.')
    with transaction.atomic():
        case = SecurityIncident.objects.create(**fields,severity=data['severity'],reported_by=request.user)
        history(case,request,'PLATFORM_ADMIN','CREATE','', 'Incident recorded.')
    return JsonResponse({'incident':serialize(case,True)},status=201)

@never_cache
@require_http_methods(['GET'])
def admin_incident_detail(request, incident_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    case = SecurityIncident.objects.filter(pk=incident_id).first()
    if case is None: return fail('Incident not found.',404)
    return JsonResponse({'incident':serialize(case,True)})

def developer_scope(user):
    qs = SecurityIncident.objects.filter(assigned_to=user)
    latest = PlatformRoleHistory.objects.filter(assignment__user=user, assignment__role='PLATFORM_DEVELOPER', action='REACTIVATE').order_by('-created_at','-pk').first()
    if latest:
        qs = qs.filter(pk__in=IncidentHistory.objects.filter(action__in=('ASSIGN','REASSIGN'), created_at__gt=latest.created_at).values('incident_id'))
    return qs


def case_history(case, user, admin=False):
    qs = case.history.all() if admin else case.history.filter(actor=user, actor_role='PLATFORM_DEVELOPER')
    return [{'id': h.pk, 'action': h.action, 'previous_status': h.previous_status,
             'new_status': h.new_status, 'created_at': h.created_at.isoformat(),
             **({'actor_id': h.actor_id, 'reason': h.reason} if admin else {})}
            for h in qs.order_by('-created_at','-pk')[:50]]


@never_cache
@require_http_methods(['GET'])
def developer_vulnerability_detail(request, incident_id):
    _, error = require_platform_developer(request)
    if error is not None: return error
    case = developer_scope(request.user).filter(pk=incident_id).first()
    if case is None: return fail('Incident not found.',404)
    return JsonResponse({'incident':serialize(case), 'history':case_history(case,request.user)})


@never_cache
@require_http_methods(['GET'])
def admin_incident_history(request, incident_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    case = SecurityIncident.objects.filter(pk=incident_id).first()
    if case is None: return fail('Incident not found.',404)
    return JsonResponse({'history':case_history(case,request.user,True)})


@never_cache
@require_http_methods(['GET'])
def developer_vulnerabilities(request):
    _, error = require_platform_developer(request)
    if error is not None: return error
    return listing(request,developer_scope(request.user))

@never_cache
@require_POST
@transaction.atomic
def admin_incident_action(request, incident_id, action):
    lock_admin_lifecycle()
    _, error = require_platform_admin(request)
    if error is not None: return error
    case = SecurityIncident.objects.select_for_update().filter(pk=incident_id).first()
    if case is None: return fail('Incident not found.',404)
    data = body(request); reason = value(data,'reason')
    if not reason: return fail('Reason required.')
    previous = case.status
    if (action == 'assign' and previous in ('OPEN','ASSIGNED')) or (action == 'reassign' and previous != 'CLOSED' and previous != 'OPEN'):
        dev = data.get('developer_id')
        if type(dev) is not int or not 0 < dev <= 9223372036854775807 or dev == request.user.pk or not active_role(dev,'PLATFORM_DEVELOPER'): return fail('Active independent Developer required.')
        reason += f'\nPrevious investigator: {case.assigned_to_id}; new investigator: {dev}'
        if action == 'reassign' or case.assigned_to_id != dev:
            case.findings = ''; case.risk = ''; case.recommended_correction = ''
            case.authorized_by = None; case.authorization_scope = ''; case.validation = ''; case.validation_passed = None
        case.assigned_to_id = dev; case.status = 'ASSIGNED'
    elif action == 'authorize' and previous == 'FINDINGS_SUBMITTED':
        if case.assigned_to_id == request.user.pk or not active_role(case.assigned_to_id,'PLATFORM_DEVELOPER') or not developer_scope(case.assigned_to).filter(pk=case.pk).exists(): return fail('Independent active assignment required.',403)
        scope = value(data,'scope')
        if not scope: return fail('Remediation scope required.')
        reason += '\nAuthorized scope: ' + scope
        case.authorization_scope = scope; case.authorized_by = request.user; case.status = 'REMEDIATION_AUTHORIZED'
    elif action == 'close' and (previous in ('OPEN','FINDINGS_SUBMITTED') or (previous == 'VALIDATION_SUBMITTED' and case.validation_passed is True)):
        if case.assigned_to_id == request.user.pk: return fail('Independent closure required.',403)
        case.status = 'CLOSED'
    elif action == 'reinvestigate' and previous in ('FINDINGS_SUBMITTED','VALIDATION_SUBMITTED','REMEDIATION_AUTHORIZED'):
        if case.assigned_to_id == request.user.pk or not active_role(case.assigned_to_id,'PLATFORM_DEVELOPER'): return fail('Independent active investigator required.',403)
        case.findings = ''; case.risk = ''; case.recommended_correction = ''
        case.status = 'ASSIGNED'; case.authorized_by = None; case.authorization_scope = ''; case.validation = ''; case.validation_passed = None
    else: return fail('Invalid incident transition.',409)
    case.save(); history(case,request,'PLATFORM_ADMIN',action.upper(),previous,reason)
    return JsonResponse({'incident':serialize(case,True)})

@never_cache
@require_POST
@transaction.atomic
def developer_incident_action(request, incident_id, action):
    lock_admin_lifecycle()
    _, error = require_platform_developer(request)
    if error is not None: return error
    case = developer_scope(request.user).select_for_update().filter(pk=incident_id).first()
    if case is None: return fail('Incident not found.',404)
    data = body(request); previous = case.status
    if action == 'investigate' and previous == 'ASSIGNED':
        findings = value(data,'findings'); correction = value(data,'recommended_correction'); risk = data.get('risk')
        if not findings or not correction or risk not in SEVERITIES: return fail('Findings, correction and risk required.')
        case.findings = findings; case.recommended_correction = correction; case.risk = risk; case.status = 'FINDINGS_SUBMITTED'
        note = findings + '\nRecommended correction: ' + correction + '\nRisk: ' + risk
    elif action == 'validate' and previous == 'REMEDIATION_AUTHORIZED':
        if case.authorized_by_id == request.user.pk or not active_role(case.authorized_by_id,'PLATFORM_ADMIN'): return fail('Active independent authorization required.',403)
        authorization = case.history.filter(action='AUTHORIZE', actor_id=case.authorized_by_id).order_by('-created_at','-pk').first()
        if authorization is None or PlatformRoleHistory.objects.filter(assignment__user_id=case.authorized_by_id, assignment__role='PLATFORM_ADMIN', action='REVOKE_ADMIN', created_at__gte=authorization.created_at).exists():
            return fail('Fresh remediation authorization required.',409)
        note = value(data,'validation'); passed = data.get('passed')
        if not note or type(passed) is not bool: return fail('Validation and boolean passed required.')
        case.validation = note; case.validation_passed = passed; case.status = 'VALIDATION_SUBMITTED'
        note = f'Passed: {passed}\n' + note
    else: return fail('Invalid incident transition.',409)
    case.save(); history(case,request,'PLATFORM_DEVELOPER',action.upper(),previous,note)
    return JsonResponse({'incident':serialize(case)})
