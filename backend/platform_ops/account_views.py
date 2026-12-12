"""Own-account endpoints; platform notices are read-only and role-scoped."""
from accounts.services.account_audit import record_change
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST, require_GET
from accounts.views import read_json
from .permissions import get_platform_role
from .admin_revocation_service import lock_admin_lifecycle
from .models import MaintenanceAnnouncement, PlatformNoticeRead, PlatformEventNotice, PlatformRoleHistory

AUDIENCE = {'PLATFORM_ADMIN': 'PLATFORM_ADMINISTRATORS', 'PLATFORM_DEVELOPER': 'PLATFORM_DEVELOPERS'}


def fail(message, status=400):
    return JsonResponse({'error': message}, status=status)


def visible_notices(assignment):
    return MaintenanceAnnouncement.objects.filter(status='PUBLISHED', audience=AUDIENCE[assignment.role], published_at__lte=timezone.now()).annotate(is_read=Exists(PlatformNoticeRead.objects.filter(assignment=assignment, announcement_id=OuterRef('pk'))))


def visible_events(assignment):
    qs = PlatformEventNotice.objects.filter(assignment=assignment)
    latest = PlatformRoleHistory.objects.filter(assignment=assignment, action='REACTIVATE').order_by('-created_at','-pk').first()
    if latest:
        qs = qs.filter(created_at__gte=latest.created_at)
    return qs


def unread_count(assignment):
    return visible_notices(assignment).filter(is_read=False).count() + visible_events(assignment).filter(read_at__isnull=True).count()


@never_cache
@require_GET
def notifications(request, role):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    try:
        page = int(request.GET.get('page', '1'))
        if not 1 <= page <= 1000000:
            raise ValueError
    except ValueError:
        return fail('Invalid page.')
    status = request.GET.get('status', 'ALL')
    if status not in ('ALL', 'READ', 'UNREAD'):
        return fail('Invalid status.')
    qs = visible_notices(assignment)
    events = visible_events(assignment)
    unread = unread_count(assignment)
    if status != 'ALL':
        qs = qs.filter(is_read=status == 'READ')
        events = events.filter(read_at__isnull=status == 'UNREAD')
    # Merge timestamps in the database; preserve integer maintenance IDs.
    from django.db.models import F, Value, CharField, BooleanField, Case, When
    notices = qs.annotate(sort_at=F('published_at'), kind=Value('MAINTENANCE',output_field=CharField()), seen=F('is_read')).values_list('sort_at','kind','pk','seen')
    workflow = events.annotate(sort_at=F('created_at'),kind=Value('EVENT',output_field=CharField()),seen=Case(When(read_at__isnull=True,then=Value(False)),default=Value(True),output_field=BooleanField())).values_list('sort_at','kind','pk','seen')
    rows = list(notices.order_by().union(workflow.order_by(),all=True).order_by('-sort_at','kind','-pk')[(page-1)*50:page*50])
    maintenance = qs.in_bulk([pk for _,kind,pk,_ in rows if kind=='MAINTENANCE'])
    event_map = events.in_bulk([pk for _,kind,pk,_ in rows if kind=='EVENT'])
    result = []
    for created_at,kind,pk,seen in rows:
        if kind == 'MAINTENANCE' and pk in maintenance:
            n = maintenance[pk]
            result.append(dict(id=pk,source=kind,title=n.title,message=n.message,category=n.category,created_at=created_at.isoformat(),is_read=seen))
        elif kind == 'EVENT' and pk in event_map:
            n = event_map[pk]
            prefix = 'admin' if role == 'PLATFORM_ADMIN' else 'developer'
            result.append(dict(id=f'EVENT-{pk}',source=n.source,title='Platform workflow update',message='A platform workflow has changed. Review your authorized workspace for details.',category=n.action,created_at=created_at.isoformat(),is_read=seen,read_url=f'/api/platform/{prefix}/notifications/events/{pk}/read/'))
    return JsonResponse({'total':qs.count()+events.count(),'page':page,'page_size':50,'unread_count':unread,'notifications':result})


@never_cache
@require_GET
def notification_count(request, role):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    return JsonResponse({'unread_count': unread_count(assignment)})


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def mark_read(request, role, notification_id):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    notice = visible_notices(assignment).filter(pk=notification_id).first()
    if notice is None:
        return fail('Notification not found.', 404)
    PlatformNoticeRead.objects.get_or_create(assignment=assignment, announcement=notice)
    return JsonResponse({'id': notice.pk, 'is_read': True})


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def mark_all_read(request, role):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    ids = list(visible_notices(assignment).filter(is_read=False).values_list('pk', flat=True))
    PlatformNoticeRead.objects.bulk_create([PlatformNoticeRead(assignment=assignment, announcement_id=pk) for pk in ids], ignore_conflicts=True)
    visible_events(assignment).filter(read_at__isnull=True).update(read_at=timezone.now())
    return JsonResponse({'unread_count': unread_count(assignment)})


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def mark_event_read(request, role, notification_id):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    notice = visible_events(assignment).select_for_update().filter(pk=notification_id).first()
    if notice is None:
        return fail('Notification not found.',404)
    if notice.read_at is None:
        notice.read_at = timezone.now()
        notice.save(update_fields=['read_at'])
    return JsonResponse({'id':f'EVENT-{notice.pk}','is_read':True})


def serialize_profile(user, assignment):
    return {'user': {'id': user.pk, 'email': user.email, 'first_name': user.first_name, 'last_name': user.last_name, 'full_name': user.get_full_name(), 'is_email_verified': user.is_email_verified}, 'role': assignment.role, 'is_senior': assignment.is_senior, 'session_status': 'CURRENT_SESSION_AUTHENTICATED', 'session_inventory_status': 'NOT_CONNECTED', 'unread_count': unread_count(assignment)}


@never_cache
@require_http_methods(['GET', 'PATCH'])
@csrf_protect
def profile(request, role):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    if request.method == 'GET':
        return JsonResponse(serialize_profile(request.user, assignment))
    data = read_json(request)
    if not data or set(data) - {'first_name', 'last_name'}:
        return fail('Only first_name and last_name may be updated.')
    values = {}
    for key, value in data.items():
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 150 or any(ord(c) < 32 for c in value):
            return fail(f'Invalid {key}.')
        values[key] = value.strip()
    with transaction.atomic():
        lock_admin_lifecycle()
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active or user.get_session_auth_hash() != request.user.get_session_auth_hash():
            return fail('Please sign in again.', 403)
        assignment, error = get_platform_role(request, role)
        if error is not None:
            return error
        for key, value in values.items():
            setattr(user, key, value)
        user.save(update_fields=list(values))
        record_change(user,"Profile name changed")
    return JsonResponse(serialize_profile(user, assignment))


@never_cache
@require_POST
@csrf_protect
def change_password(request, role):
    assignment, error = get_platform_role(request, role)
    if error is not None:
        return error
    data = read_json(request)
    keys = {'current_password', 'new_password', 'confirm_password'}
    if not data or set(data) != keys or any(not isinstance(data[k], str) or not data[k] or len(data[k]) > 1024 for k in keys):
        return fail('All three password fields are required.')
    if data['new_password'] != data['confirm_password']:
        return fail('New passwords do not match.')
    with transaction.atomic():
        lock_admin_lifecycle()
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active or user.get_session_auth_hash() != request.user.get_session_auth_hash():
            return fail('Please sign in again.', 403)
        assignment, error = get_platform_role(request, role)
        if error is not None:
            return error
        if not user.check_password(data['current_password']):
            return fail('Current password is incorrect.')
        if data['current_password'] == data['new_password']:
            return fail('Choose a different password.')
        try:
            validate_password(data['new_password'], user=user)
        except ValidationError as exc:
            return JsonResponse({'error': 'Password validation failed.', 'details': exc.messages}, status=400)
        user.set_password(data['new_password'])
        user.save(update_fields=['password'])
        record_change(user,"Password changed")
    update_session_auth_hash(request, user)
    return JsonResponse({'message': 'Password changed successfully.'})
