"""PA-07 operational notices. No infrastructure changes or automatic dispatch."""
import json
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_GET, require_POST
from .models import MaintenanceAnnouncement, MaintenanceHistory, ConfigurationProposal, ConfigurationHistory
from .permissions import require_platform_admin

CATEGORIES = ('SERVICE_INFORMATION', 'MAINTENANCE_NOTICE', 'SECURITY_NOTICE', 'PLATFORM_ADVISORY')
AUDIENCES = ('ALL_SCHOOL_WORKSPACES', 'PLATFORM_ADMINISTRATORS', 'PLATFORM_DEVELOPERS')


def fail(message, status=400):
    return JsonResponse({'error': message}, status=status)


def data_from(request):
    try:
        value = json.loads(request.body)
        return value if isinstance(value, dict) else None
    except (ValueError, UnicodeError):
        return None


def text(data, key, limit):
    v = data.get(key)
    return v.strip() if isinstance(v, str) and 0 < len(v.strip()) <= limit else None


def serialize(n):
    result = {k: getattr(n, k) for k in ('id','title','message','category','audience','status','version','created_by_id')}
    for k in ('starts_at','ends_at','created_at','published_at','retired_at'):
        v = getattr(n,k)
        result[k] = v.isoformat() if v else None
    return result


def validated(data):
    title, message = text(data,'title',255), text(data,'message',4000)
    category, audience = data.get('category'), data.get('audience')
    if not title or not message or category not in CATEGORIES or audience not in AUDIENCES:
        raise ValueError('Invalid title, message, category or audience.')
    start, end = data.get('starts_at'), data.get('ends_at')
    if start is not None or end is not None:
        if not isinstance(start,str) or not isinstance(end,str):
            raise ValueError('Both timestamps are required.')
        start, end = parse_datetime(start), parse_datetime(end)
        if not start or not end or timezone.is_naive(start) or timezone.is_naive(end) or end <= start:
            raise ValueError('Provide an ordered, timezone-aware window.')
    elif category == 'MAINTENANCE_NOTICE':
        raise ValueError('Maintenance notices require a window.')
    return dict(title=title,message=message,category=category,audience=audience,starts_at=start,ends_at=end)


def record(n, request, action, previous, reason):
    MaintenanceHistory.objects.create(announcement=n,actor=request.user,action=action,previous_status=previous,new_status=n.status,reason=reason,snapshot=serialize(n))


@never_cache
@require_GET
def platform_settings(request):
    _, error = require_platform_admin(request)
    if error is not None: return error
    return JsonResponse({'settings': [], 'configuration_status': 'CATALOG_NOT_APPROVED', 'updates_enabled': False, 'proposals_enabled': True, 'configuration_areas': 4, 'approved_changes': ConfigurationProposal.objects.filter(status='APPROVED').count(), 'pending_changes': ConfigurationProposal.objects.filter(status='PENDING').count(), 'configuration_history': ConfigurationHistory.objects.count()})


@never_cache
@require_http_methods(['GET','POST'])
@transaction.atomic
def maintenance_list(request):
    _, error = require_platform_admin(request)
    if error is not None: return error
    if request.method == 'GET':
        qs = MaintenanceAnnouncement.objects.all()
        status = request.GET.get('status','ALL')
        if status != 'ALL':
            if status not in MaintenanceAnnouncement.Status.values: return fail('Invalid status.')
            qs = qs.filter(status=status)
        try:
            page = int(request.GET.get('page','1'))
            if not 1 <= page <= 1000000: raise ValueError
        except ValueError: return fail('Invalid page.')
        return JsonResponse({'total':qs.count(),'page':page,'page_size':50,'announcements':[serialize(n) for n in qs.order_by('-created_at','-pk')[(page-1)*50:page*50]]})
    data = data_from(request)
    if data is None: return fail('Invalid JSON.')
    try: fields = validated(data)
    except (ValueError,OverflowError): return fail('Invalid notice fields or window.')
    n = MaintenanceAnnouncement.objects.create(**fields,created_by=request.user)
    record(n,request,'CREATE','','Draft created.')
    return JsonResponse({'announcement':serialize(n)},status=201)


@never_cache
@require_http_methods(['GET','PATCH'])
@transaction.atomic
def maintenance_detail(request, notice_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    n = MaintenanceAnnouncement.objects.select_for_update().filter(pk=notice_id).first()
    if n is None: return fail('Notice not found.',404)
    if request.method == 'GET': return JsonResponse({'announcement':serialize(n)})
    data = data_from(request)
    if data is None: return fail('Invalid JSON.')
    if n.status != 'DRAFT' or type(data.get('expected_version')) is not int or data['expected_version'] != n.version: return fail('Draft or version conflict.',409)
    reason = text(data,'reason',4000)
    if not reason: return fail('Reason required.')
    merged = serialize(n)
    merged.update({k:v for k,v in data.items() if k in ('title','message','category','audience','starts_at','ends_at')})
    try: fields = validated(merged)
    except (ValueError,OverflowError): return fail('Invalid notice fields or window.')
    for k,v in fields.items(): setattr(n,k,v)
    n.version += 1; n.save()
    record(n,request,'UPDATE','DRAFT',reason)
    return JsonResponse({'announcement':serialize(n)})


@never_cache
@require_POST
@transaction.atomic
def maintenance_action(request, notice_id, action):
    _, error = require_platform_admin(request)
    if error is not None: return error
    n = MaintenanceAnnouncement.objects.select_for_update().filter(pk=notice_id).first()
    if n is None: return fail('Notice not found.',404)
    data = data_from(request)
    if data is None: return fail('Invalid JSON.')
    reason = text(data,'reason',4000)
    if not reason: return fail('Reason required.')
    if type(data.get('expected_version')) is not int or data['expected_version'] != n.version: return fail('Version conflict.',409)
    previous = n.status
    if action == 'publish' and previous == 'DRAFT':
        if n.ends_at and n.ends_at <= timezone.now(): return fail('Notice window has ended.',409)
        n.status = 'PUBLISHED'; n.published_at = timezone.now()
    elif action == 'retire' and previous == 'PUBLISHED':
        n.status = 'RETIRED'; n.retired_at = timezone.now()
    else: return fail('Invalid lifecycle transition.',409)
    n.version += 1; n.save()
    record(n,request,action.upper(),previous,reason)
    return JsonResponse({'announcement':serialize(n)})


@never_cache
@require_GET
def maintenance_history(request, notice_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    if not MaintenanceAnnouncement.objects.filter(pk=notice_id).exists(): return fail('Notice not found.',404)
    qs = MaintenanceHistory.objects.filter(announcement_id=notice_id).order_by('-created_at','-pk')
    try:
        page = int(request.GET.get('page','1'))
        if not 1 <= page <= 1000000: raise ValueError
    except ValueError: return fail('Invalid page.')
    return JsonResponse({'total':qs.count(),'page':page,'page_size':50,'history':[{'id':h.pk,'actor_id':h.actor_id,'action':h.action,'reason':h.reason,'snapshot':h.snapshot,'created_at':h.created_at.isoformat()} for h in qs[(page-1)*50:page*50]]})
