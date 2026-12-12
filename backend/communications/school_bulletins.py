from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from accounts.views import read_json
from academics.enrollment_views import get_role_membership
from .models import SchoolBulletin


def public_fields(bulletin):
    return {"id": bulletin.pk, "title": bulletin.title, "content": bulletin.content,
            "published_at": bulletin.published_at.isoformat()}


def published(membership):
    return SchoolBulletin.objects.filter(school_id=membership.school_id,
                                         published_at__lte=timezone.now()).order_by("-published_at", "-pk")


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def school_bulletins(request):
    member, denied = get_role_membership(request, "SCHOOL_ADMIN")
    if denied is not None:
        return denied
    if request.method == "GET":
        return JsonResponse({"announcements": [dict(public_fields(b), include_guardians=b.include_guardians)
                                                for b in published(member)]})
    data = read_json(request)
    if not isinstance(data, dict) or set(data) - {"title", "content", "include_guardians"}:
        return JsonResponse({"error": "Provide a title and announcement text."}, status=400)
    if type(data.get("include_guardians", False)) is not bool:
        return JsonResponse({"error": "Invalid guardian audience."}, status=400)
    for key, limit in (("title", 200), ("content", 10000)):
        if not isinstance(data[key], str) or not 1 <= len(data[key].strip()) <= limit:
            return JsonResponse({"error": f"Enter a {key} between 1 and {limit} characters."}, status=400)
    bulletin = SchoolBulletin.objects.create(school_id=member.school_id, author=member,
                                            include_guardians=data.get("include_guardians", False),
                                            title=data["title"].strip(), content=data["content"].strip())
    return JsonResponse(public_fields(bulletin), status=201)


@never_cache
@require_GET
def student_bulletins(request):
    member, denied = get_role_membership(request, "STUDENT")
    if denied is not None:
        return denied
    read = set(member.read_school_bulletins.filter(school_id=member.school_id).values_list("pk", flat=True))
    items = [dict(public_fields(b), is_read=b.pk in read) for b in published(member)]
    return JsonResponse({"announcements": items, "unread_count": sum(not b["is_read"] for b in items)})


@never_cache
@csrf_protect
@require_POST
def read_bulletin(request, bulletin_id):
    member, denied = get_role_membership(request, "STUDENT")
    if denied is not None:
        return denied
    bulletin = published(member).filter(pk=bulletin_id).first()
    if bulletin is None:
        return JsonResponse({"error": "Announcement not found."}, status=404)
    bulletin.read_by.add(member)
    return JsonResponse({"is_read": True})


@never_cache
@require_GET
def guardian_bulletins(request):
    member, denied = get_role_membership(request, "PARENT")
    if denied is not None:
        return denied
    return JsonResponse({"announcements": [public_fields(b) for b in published(member).filter(include_guardians=True)]})
