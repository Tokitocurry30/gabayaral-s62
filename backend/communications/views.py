from django.db import transaction
from django.db.models import F, Prefetch
from django.views.decorators.cache import never_cache
from django.http import JsonResponse

from django.views.decorators.http import (
    require_http_methods,
    require_GET,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import SchoolRoleAssignment

from academics.views import valid_id

from academics.enrollment_views import get_role_membership

from .models import (
    Announcement,
    AnnouncementVersion,
    AnnouncementTarget,
    AnnouncementRead,
)

from .announcement_service import (
    teacher_offerings,
    latest_versions,
    student_announcements,
    serialize_announcement,
)

from .notification_service import notify_announcement


# ==========================================
# TEACHER - ANNOUNCEMENTS
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def teacher_announcements(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    allowed_offerings = teacher_offerings(membership)

    # Retrieve teacher announcements

    if request.method == "GET":

        versions = latest_versions().filter(
            announcement__author=membership,
            targets__subject_offering_id__in=allowed_offerings,
        ).select_related(
            "announcement__author__user",
        ).distinct().order_by("-published_at", "-pk")

        targets = AnnouncementTarget.objects.filter(
            subject_offering_id__in=allowed_offerings
        ).select_related("subject_offering__subject", "subject_offering__section")
        announcements = []
        for version in versions.prefetch_related(Prefetch("targets", queryset=targets, to_attr="allowed_targets")):
            row = serialize_announcement(version)
            row["audiences"] = [
                {"id": target.subject_offering_id, "subject": target.subject_offering.subject.name,
                 "section": target.subject_offering.section.name}
                for target in version.allowed_targets
            ]
            announcements.append(row)
        return JsonResponse({"announcements": announcements})

    # Publish announcement

    data = read_json(request)

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    title = data.get("title")
    content = data.get("content")

    offering_ids = data.get("subject_offering_ids")

    requires_ack = data.get(
        "requires_parent_acknowledgment",
        False,
    )

    if (
        not isinstance(title, str)
        or not title.strip()
        or len(title.strip()) > 255
    ):
        return JsonResponse(
            {"error": "Valid title is required."},
            status=400,
        )

    if (
        not isinstance(content, str)
        or not content.strip()
        or len(content) > 20000
    ):
        return JsonResponse(
            {"error": "Valid announcement content is required."},
            status=400,
        )

    if (
        not isinstance(offering_ids, list)
        or not offering_ids
        or len(offering_ids) > 100
        or not all(valid_id(value) for value in offering_ids)
    ):
        return JsonResponse(
            {"error": "Valid subject offering IDs are required."},
            status=400,
        )

    if type(requires_ack) is not bool:
        return JsonResponse(
            {"error": "Invalid acknowledgment setting."},
            status=400,
        )

    offering_ids = set(offering_ids)

    authorized_ids = set(
        allowed_offerings.filter(
            subject_offering_id__in=offering_ids,
        )
    )

    if offering_ids != authorized_ids:
        return JsonResponse(
            {
                "error": (
                    "You are not assigned to "
                    "every selected class."
                )
            },
            status=403,
        )

    with transaction.atomic():

        # Create announcement

        announcement = Announcement.objects.create(
            author=membership,
        )

        # Create announcement version

        version = AnnouncementVersion.objects.create(
            announcement=announcement,
            version_number=1,
            title=title.strip(),
            content=content.strip(),
            requires_parent_acknowledgment=requires_ack,
        )

        # Create announcement targets

        AnnouncementTarget.objects.bulk_create([
            AnnouncementTarget(
                version=version,
                subject_offering_id=offering_id,
            )
            for offering_id in offering_ids
        ])

        # Automatically notify eligible students

        notify_announcement(version)

    return JsonResponse({
        "message": "Announcement published successfully.",
        "announcement": serialize_announcement(version),
    }, status=201)


# ==========================================
# STUDENT - ANNOUNCEMENT FEED
# ==========================================

def _student_feed_items(versions, enrollments):
    read_ids = set(AnnouncementRead.objects.filter(
        enrollment__in=enrollments,
        version__in=versions,
        version__targets__subject_offering_id=F("enrollment__subject_offering_id"),
    ).values_list("version_id", flat=True))
    targets = AnnouncementTarget.objects.filter(
        subject_offering_id__in=enrollments.values("subject_offering_id"),
    ).select_related("subject_offering__subject", "subject_offering__section")
    items = []
    for version in versions.prefetch_related(Prefetch(
        "targets", queryset=targets, to_attr="student_targets",
    )):
        item = serialize_announcement(version)
        item["is_read"] = version.pk in read_ids
        item["subjects"] = [
            {"subject_offering_id": t.subject_offering_id,
             "subject": t.subject_offering.subject.name,
             "section": t.subject_offering.section.name}
            for t in version.student_targets
        ]
        items.append(item)
    return items


@never_cache
@require_GET
def student_announcement_feed(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error
    status = request.GET.get("status", "ALL").upper()
    if status not in ("ALL", "READ", "UNREAD"):
        return JsonResponse({"error": "Invalid status."}, status=400)
    offering = request.GET.get("subject_offering_id")
    versions, enrollments = student_announcements(membership)
    if offering is not None:
        if not offering.isascii() or not offering.isdecimal() or len(offering) > 19 or not 0 < int(offering) <= 9223372036854775807:
            return JsonResponse({"error": "Invalid subject_offering_id."}, status=400)
        eligible = enrollments.filter(subject_offering_id=int(offering))
        versions = versions.filter(pk__in=AnnouncementTarget.objects.filter(
            subject_offering_id__in=eligible.values("subject_offering_id")
        ).values("version_id"))
    items = _student_feed_items(versions, enrollments)
    total = len(items)
    unread = sum(not item["is_read"] for item in items)
    if status != "ALL":
        items = [item for item in items if item["is_read"] == (status == "READ")]
    return JsonResponse({"total_announcements": total, "unread_count": unread,
                         "total_filtered": len(items), "announcements": items})


@never_cache
@require_GET
def student_announcement_detail(request, version_id):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error
    if not valid_id(version_id):
        return JsonResponse({"error": "Invalid announcement version ID."}, status=400)
    versions, enrollments = student_announcements(membership)
    items = _student_feed_items(versions.filter(pk=version_id), enrollments)
    if not items:
        return JsonResponse({"error": "Announcement not found."}, status=404)
    return JsonResponse({"announcement": items[0]})


# ==========================================
# STUDENT - MARK ANNOUNCEMENT AS READ
# ==========================================

@never_cache
@require_POST
@csrf_protect
def mark_announcement_read(request, version_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not valid_id(version_id):
        return JsonResponse(
            {"error": "Invalid announcement version ID."},
            status=400,
        )

    versions, enrollments = student_announcements(
        membership
    )

    version = versions.filter(
        pk=version_id,
    ).first()

    if version is None:
        return JsonResponse(
            {"error": "Announcement not found."},
            status=404,
        )

    target_ids = version.targets.values_list(
        "subject_offering_id",
        flat=True,
    )

    eligible_enrollments = enrollments.filter(
        subject_offering_id__in=target_ids,
    )

    with transaction.atomic():

        eligible = list(eligible_enrollments)
        if not eligible:
            return JsonResponse({"error": "Announcement not found."}, status=404)
        for enrollment in eligible:

            AnnouncementRead.objects.get_or_create(
                version=version,
                enrollment=enrollment,
            )

    return JsonResponse({
        "message": "Announcement marked as read.",
        "version_id": version.pk,
        "is_read": True,
    })