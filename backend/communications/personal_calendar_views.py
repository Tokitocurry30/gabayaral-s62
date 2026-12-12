from datetime import datetime

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from academics.enrollment_views import get_role_membership, read_json
from schools.models import SchoolRoleAssignment
from .models import PersonalCalendarEvent


def private_events(membership):
    return PersonalCalendarEvent.objects.filter(owner=membership, deleted_at__isnull=True)


def serialize_personal_event(event):
    return {"id": f"PERSONAL:{event.pk}", "personal_event_id": event.pk,
            "type": "PERSONAL", "title": event.title, "description": event.description,
            "starts_at": event.starts_at.isoformat(),
            "ends_at": event.ends_at.isoformat() if event.ends_at else None,
            "subject_offering_id": None, "subject": None, "section": None,
            "visibility": "PRIVATE", "can_edit": True,
            "updated_at": event.updated_at.isoformat()}


def parse_fields(data):
    if not isinstance(data, dict) or set(data) - {"title", "description", "starts_at", "ends_at"}:
        raise ValueError("Only title, description, starts_at and ends_at are accepted.")
    title = data.get("title")
    desc = data.get("description", "")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 255:
        raise ValueError("Title is required (maximum 255 characters).")
    if not isinstance(desc, str) or len(desc) > 4000:
        raise ValueError("Description must be text of at most 4000 characters.")
    def parse_time(value):
        if not isinstance(value, str) or len(value) > 64:
            raise ValueError("Use an ISO 8601 datetime with timezone offset.")
        dt = datetime.fromisoformat(value)
        if timezone.is_naive(dt):
            raise ValueError("Datetime must include a timezone offset.")
        # Avoid overflow when converting extreme dates to UTC.
        if not 1900 <= dt.year <= 9998:
            raise ValueError("Datetime outside supported range.")
        return dt
    start = parse_time(data.get("starts_at"))
    end = parse_time(data["ends_at"]) if data.get("ends_at") is not None else None
    if end is not None and end <= start:
        raise ValueError("End must follow start.")
    return {"title": title.strip(), "description": desc, "starts_at": start, "ends_at": end}


@require_http_methods(["POST"])
@csrf_protect
@never_cache
def create_personal_event(request, role=SchoolRoleAssignment.Role.STUDENT):
    membership, error = get_role_membership(request, role)
    if error is not None:
        return error
    try:
        fields = parse_fields(read_json(request))
    except (ValueError, OverflowError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    event = PersonalCalendarEvent.objects.create(owner=membership, **fields)
    return JsonResponse({"event": serialize_personal_event(event)}, status=201)


@require_http_methods(["GET", "PUT", "DELETE"])
@csrf_protect
@never_cache
def personal_event_detail(request, event_id, role=SchoolRoleAssignment.Role.STUDENT):
    membership, error = get_role_membership(request, role)
    if error is not None:
        return error
    with transaction.atomic():
        queryset = private_events(membership)
        if request.method != "GET":
            queryset = queryset.select_for_update()
        event = queryset.filter(pk=event_id).first()
        if event is None:
            return JsonResponse({"error": "Event not found."}, status=404)
        if request.method == "DELETE":
            event.deleted_at = timezone.now()
            event.save(update_fields=["deleted_at", "updated_at"])
            return JsonResponse({"deleted": True})
        if request.method == "PUT":
            try:
                fields = parse_fields(read_json(request))
            except (ValueError, OverflowError) as exc:
                return JsonResponse({"error": str(exc)}, status=400)
            for key, value in fields.items():
                setattr(event, key, value)
            event.save(update_fields=[*fields, "updated_at"])
        return JsonResponse({"event": serialize_personal_event(event)})


def personal_events_in_range(membership, lower, upper):
    return private_events(membership).filter(starts_at__lt=upper).filter(
        Q(ends_at__gt=lower) | Q(ends_at__isnull=True, starts_at__gte=lower)
    ).order_by("starts_at", "pk")

@never_cache
@require_http_methods(["GET"])
def teacher_private_calendar(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if error is not None:
        return error
    events = private_events(membership).order_by("starts_at", "pk")
    return JsonResponse({"events": [serialize_personal_event(event) for event in events]})
