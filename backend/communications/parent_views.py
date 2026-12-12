from django.db.models import F, Q
from django.utils import timezone
from django.views.decorators.cache import never_cache
from assessments.student_grade_views import scoped_student_grades, serialize_student_grade
from django.http import JsonResponse

from django.views.decorators.http import (
    require_GET,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from schools.models import SchoolRoleAssignment

from schools.guardian_views import active_guardian_links

from academics.views import valid_id

from academics.enrollment_views import (
    get_role_membership,
    active_student_enrollments,
)

from assessments.models import (
    Activity,
    ActivitySubmission,
)

from assessments.activity_service import serialize_activity

from .models import ParentAcknowledgment

from .announcement_service import (
    latest_versions,
    teacher_offerings,
    serialize_announcement,
)


# ==========================================
# PARENT AUTHORIZATION
# ==========================================

def authorize_parent_link(request, link_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return None, error

    if not valid_id(link_id):
        return None, JsonResponse(
            {"error": "Invalid guardian link ID."},
            status=400,
        )

    link = active_guardian_links(
        membership.school_id
    ).filter(
        pk=link_id,
        guardian=membership,
    ).select_related(
        "section_enrollment__membership__user",
    ).first()

    if link is None:
        return None, JsonResponse(
            {"error": "Verified guardian connection not found."},
            status=404,
        )

    return link, None


def child_enrollments(link):

    return active_student_enrollments(
        link.guardian.school_id
    ).filter(
        section_enrollment=link.section_enrollment,
    )


def child_announcements(link):

    offering_ids = child_enrollments(link).values_list(
        "subject_offering_id",
        flat=True,
    )

    return latest_versions().filter(
        announcement__author__school_id=link.guardian.school_id,
        targets__subject_offering_id__in=offering_ids,
    ).select_related(
        "announcement__author__user",
    ).distinct().order_by("-published_at")


# ==========================================
# PARENT - CHILD DASHBOARD
# ==========================================

@require_GET
@never_cache
def parent_child_dashboard(request, link_id):

    link, error = authorize_parent_link(
        request,
        link_id,
    )

    if error is not None:
        return error

    enrollments = child_enrollments(link)

    now = timezone.now()
    from assessments.models import ActivityVersion
    from django.db.models import OuterRef, Subquery

    latest = ActivityVersion.objects.filter(
        activity_id=OuterRef("activity_id"), published_at__lte=now,
    ).order_by("-version_number", "-pk").values("pk")[:1]
    versions_qs = ActivityVersion.objects.filter(pk=Subquery(latest),
        activity__author__school_id=link.guardian.school_id,
        activity__subject_offering_id__in=enrollments.values("subject_offering_id"),
        activity__is_active=True,
    ).select_related("activity__subject_offering__subject", "activity__subject_offering__section", "activity__author__user")
    submissions = ActivitySubmission.objects.filter(
        activity_id__in=versions_qs.values("activity_id"), enrollment__in=enrollments,
        enrollment__subject_offering_id=F("activity__subject_offering_id"),
    )
    submission_map = {row.activity_id: row for row in submissions}
    records = scoped_student_grades(link.section_enrollment.membership).filter(
        enrollment__in=enrollments,
    ).filter(Q(grade_released_at__lte=now) | Q(feedback_released_at__lte=now)).select_related(
        "enrollment__subject_offering__subject", "enrollment__subject_offering__section",
        "activity_submission__activity", "quiz_attempt__version",
    ).order_by("-created_at", "-pk")
    visible = [serialize_student_grade(row, now) for row in records]
    grade_map = {row["submission_id"]: row for row in visible if row["submission_id"] is not None}
    activity_results = []
    for version in versions_qs.order_by("due_at", "pk"):
        activity = version.activity
        submission = submission_map.get(activity.pk)
        grade = grade_map.get(submission.pk) if submission else None
        item = serialize_activity(activity)
        item.update(title=version.title, instructions=version.instructions,
                    due_at=version.due_at.isoformat(), max_score=version.max_score,
                    activity_version_id=version.pk, is_overdue=now >= version.due_at)
        item["status"] = ("GRADED" if grade and grade["grade_released"] else
                          "SUBMITTED" if submission else "OVERDUE" if item["is_overdue"] else "PENDING")
        item["score"] = grade["score"] if grade else None
        item["feedback"] = grade["feedback"] if grade else None
        if grade:
            item["max_score"] = grade["max_score"]
        activity_results.append(item)

    versions = child_announcements(link)

    acknowledged_ids = set(
        ParentAcknowledgment.objects.filter(
            guardian_link=link,
            version__in=versions,
        ).values_list("version_id", flat=True)
    )

    announcements = []

    for version in versions:

        item = serialize_announcement(version)

        item["is_acknowledged"] = (
            version.pk in acknowledged_ids
        )

        announcements.append(item)

    pending_acknowledgments = sum(
        item["requires_parent_acknowledgment"]
        and not item["is_acknowledged"]
        for item in announcements
    )

    student = link.section_enrollment.membership.user

    return JsonResponse({
        "student": {
            "id": student.pk,
            "name": student.get_full_name(),
        },

        "statistics": {
            "total_activities": len(activity_results),

            "submitted_activities": sum(
                item["status"] in ("SUBMITTED", "GRADED")
                for item in activity_results
            ),

            "pending_activities": sum(
                item["status"] == "PENDING"
                for item in activity_results
            ),

            "overdue_activities": sum(
                item["status"] == "OVERDUE"
                for item in activity_results
            ),

            "pending_acknowledgments": pending_acknowledgments,
        },

        "activities": activity_results,
        "recent_grades": [{k: v for k, v in row.items() if k not in ("submission_id", "attempt_id", "enrollment_id")} for row in visible[:5]],

        "announcements": announcements,
    })


# ==========================================
# PARENT - ACKNOWLEDGE ANNOUNCEMENT
# ==========================================

@require_POST
@csrf_protect
@never_cache
def acknowledge_announcement(request, link_id, version_id):

    link, error = authorize_parent_link(
        request,
        link_id,
    )

    if error is not None:
        return error

    if not valid_id(version_id):
        return JsonResponse(
            {"error": "Invalid announcement version ID."},
            status=400,
        )

    version = child_announcements(link).filter(
        pk=version_id,
        requires_parent_acknowledgment=True,
    ).first()

    if version is None:
        return JsonResponse(
            {"error": "Eligible announcement not found."},
            status=404,
        )

    acknowledgment, created = (
        ParentAcknowledgment.objects.get_or_create(
            guardian_link=link,
            version=version,
        )
    )

    return JsonResponse({
        "message": "Announcement acknowledged successfully.",
        "version_id": version.pk,
        "guardian_link_id": link.pk,
        "is_acknowledged": True,
        "acknowledged_at": (
            acknowledgment.acknowledged_at.isoformat()
        ),
    }, status=201 if created else 200)


# ==========================================
# TEACHER - MONITOR ACKNOWLEDGMENTS
# ==========================================

@require_GET
@never_cache
def teacher_acknowledgments(request, version_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(version_id):
        return JsonResponse(
            {"error": "Invalid announcement version ID."},
            status=400,
        )

    allowed_offerings = teacher_offerings(membership)

    version = latest_versions().filter(
        pk=version_id,
        announcement__author=membership,
        requires_parent_acknowledgment=True,
        targets__subject_offering_id__in=allowed_offerings,
    ).distinct().first()

    if version is None:
        return JsonResponse(
            {"error": "Announcement not found."},
            status=404,
        )

    target_ids = version.targets.filter(
        subject_offering_id__in=allowed_offerings,
    ).values_list(
        "subject_offering_id",
        flat=True,
    )

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        subject_offering_id__in=target_ids,
    )

    links = active_guardian_links(
        membership.school_id
    ).filter(
        section_enrollment_id__in=enrollments.values_list(
            "section_enrollment_id",
            flat=True,
        ),
    ).select_related(
        "guardian__user",
        "section_enrollment__membership__user",
    )

    acknowledgments = {
        record.guardian_link_id: record
        for record in ParentAcknowledgment.objects.filter(
            version=version,
            guardian_link__in=links,
        )
    }

    results = []

    for link in links:

        record = acknowledgments.get(link.pk)

        results.append({
            "guardian_link_id": link.pk,
            "section": link.section_enrollment.section.name,

            "guardian_name": (
                link.guardian.user.get_full_name()
            ),

            "student_name": (
                link.section_enrollment
                .membership.user.get_full_name()
            ),

            "is_acknowledged": record is not None,

            "acknowledged_at": (
                record.acknowledged_at.isoformat()
                if record
                else None
            ),
        })

    return JsonResponse({
        "version_id": version.pk,
        "title": version.title,
        "total_guardians": len(results),
        "acknowledged_count": len(acknowledgments),
        "pending_count": len(results) - len(acknowledgments),
        "guardians": results,
    })

# S4.3: current eligible versions and receipts, never student read state.
def _parent_announcement_item(version, receipt):
    item = serialize_announcement(version)
    item.update(
        is_acknowledged=receipt is not None,
        acknowledged_at=receipt.acknowledged_at.isoformat() if receipt else None,
        acknowledgment_pending=version.requires_parent_acknowledgment and receipt is None,
    )
    return item


@require_GET
@never_cache
def parent_child_announcements(request, link_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    status = request.GET.get("status", "ALL").upper()
    if status not in ("ALL", "PENDING", "ACKNOWLEDGED", "NOT_REQUIRED"):
        return JsonResponse({"error": "Invalid acknowledgment status."}, status=400)
    versions = child_announcements(link).order_by("-published_at", "-pk")
    offering = request.GET.get("subject_offering_id")
    if offering is not None:
        if not offering.isascii() or not offering.isdecimal() or len(offering) > 18 or not valid_id(int(offering)):
            return JsonResponse({"error": "Invalid subject offering ID."}, status=400)
        offering = int(offering)
        if not child_enrollments(link).filter(subject_offering_id=offering).exists():
            return JsonResponse({"error": "Subject offering not found."}, status=404)
        versions = versions.filter(targets__subject_offering_id=offering).distinct()
    receipts = {r.version_id: r for r in ParentAcknowledgment.objects.filter(guardian_link=link, version__in=versions)}
    items = [_parent_announcement_item(v, receipts.get(v.pk)) for v in versions]
    pending = sum(i["acknowledgment_pending"] for i in items)
    if status == "PENDING":
        items = [i for i in items if i["acknowledgment_pending"]]
    elif status == "ACKNOWLEDGED":
        items = [i for i in items if i["is_acknowledged"]]
    elif status == "NOT_REQUIRED":
        items = [i for i in items if not i["requires_parent_acknowledgment"]]
    return JsonResponse({"guardian_link_id": link.pk, "pending_count": pending, "total": len(items), "announcements": items})


@require_GET
@never_cache
def parent_announcement_detail(request, link_id, version_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    version = child_announcements(link).filter(pk=version_id).first()
    if version is None:
        return JsonResponse({"error": "Eligible announcement not found."}, status=404)
    receipt = ParentAcknowledgment.objects.filter(guardian_link=link, version=version).first()
    return JsonResponse(_parent_announcement_item(version, receipt))


@require_GET
@never_cache
def parent_acknowledgment_history(request, link_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    # Receipts only; do not expose superseded content or withdrawn audiences.
    receipts = ParentAcknowledgment.objects.filter(
        guardian_link=link,
        version__announcement__author__school_id=link.guardian.school_id,
        version__published_at__lte=timezone.now(),
    ).select_related("version").order_by("-acknowledged_at", "-pk")
    return JsonResponse({"guardian_link_id": link.pk, "receipts": [
        {"announcement_id": r.version.announcement_id, "version_id": r.version_id,
         "version_number": r.version.version_number, "acknowledged_at": r.acknowledged_at.isoformat()}
        for r in receipts
    ]})
