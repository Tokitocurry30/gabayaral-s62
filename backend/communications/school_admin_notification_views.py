
from django.db import transaction
from django.http import JsonResponse
from .inbox_pagination import inbox_page
from django.utils import timezone

from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from schools.models import SchoolRoleAssignment

from academics.enrollment_views import get_role_membership

from .school_admin_notification_service import (
    school_admin_notifications,
)


# ==========================================
# SCHOOL ADMIN NOTIFICATION INBOX
# ==========================================

@never_cache
@require_GET
def school_admin_notification_list(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    notifications = school_admin_notifications(membership)

    total = notifications.count()

    unread_count = notifications.filter(
        is_read=False,
    ).count()

    read_count = total - unread_count

    status = request.GET.get("status", "ALL").upper()

    if status not in ("ALL", "READ", "UNREAD"):
        return JsonResponse(
            {"error": "Invalid notification status."},
            status=400,
        )

    if status == "READ":
        notifications = notifications.filter(is_read=True)

    elif status == "UNREAD":
        notifications = notifications.filter(is_read=False)

    category = request.GET.get("category", "").strip()

    if category and category.upper() != "ALL":
        notifications = notifications.filter(
            category__iexact=category,
        )

    search = request.GET.get("search", "").strip()

    if search:
        from django.db.models import Q

        notifications = notifications.filter(
            Q(title__icontains=search)
            | Q(message__icontains=search)
            | Q(category__icontains=search)
            | Q(related_type__icontains=search)
        )

    try:
        records, next_before = inbox_page(notifications, request.GET.get("before"))
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    return JsonResponse({
        "total_notifications": total,
        "unread_count": unread_count,
        "read_count": read_count,
        "filtered_count": notifications.count(),
        "next_before": next_before,

        "notifications": [
            {
                "id": item.pk,
                "title": item.title,
                "message": item.message,
                "body": item.message,
                "category": item.category,
                "related_type": item.related_type,
                "related_id": item.related_id,
                "related_reference": (
                    str(item.related_id)
                    if item.related_id is not None
                    else ""
                ),
                "created_at": item.created_at.isoformat(),
                "read_at": (
                    item.read_at.isoformat()
                    if item.read_at else None
                ),
                "is_read": item.is_read,
                "status": (
                    "read" if item.is_read else "unread"
                ),
            }
            for item in records
        ],
    })


# ==========================================
# SCHOOL ADMIN UNREAD COUNT
# ==========================================

@never_cache
@require_GET
def school_admin_unread_notification_count(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    count = school_admin_notifications(
        membership,
    ).filter(
        is_read=False,
    ).count()

    return JsonResponse({
        "unread_count": count,
    })


# ==========================================
# MARK ONE NOTIFICATION AS READ
# ==========================================

@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def mark_school_admin_notification_read(
    request,
    notification_id,
):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    notifications = school_admin_notifications(
        membership,
    )

    notification = notifications.select_for_update().filter(
        pk=notification_id,
    ).first()

    if notification is None:
        return JsonResponse(
            {"error": "Notification not found."},
            status=404,
        )

    if not notification.is_read:

        notification.is_read = True
        notification.read_at = timezone.now()

        notification.save(
            update_fields=["is_read", "read_at"],
        )

    return JsonResponse({
        "message": "Notification marked as read.",
        "id": notification.pk,
        "is_read": notification.is_read,
        "read_at": notification.read_at.isoformat(),
    })


# ==========================================
# MARK ALL NOTIFICATIONS AS READ
# ==========================================

@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def mark_all_school_admin_notifications_read(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    notifications = school_admin_notifications(
        membership,
    )

    updated = notifications.filter(
        is_read=False,
    ).update(
        is_read=True,
        read_at=timezone.now(),
    )

    return JsonResponse({
        "message": "All notifications marked as read.",
        "updated_count": updated,
        "unread_count": notifications.filter(
            is_read=False,
        ).count(),
    })
