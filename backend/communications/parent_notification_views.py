from django.views.decorators.cache import never_cache
from django.http import JsonResponse
from .inbox_pagination import inbox_page
from django.utils import timezone

from django.views.decorators.http import (
    require_GET,
    require_POST,
)

from django.views.decorators.csrf import (
    csrf_protect,
)

from schools.models import SchoolRoleAssignment

from academics.enrollment_views import (
    get_role_membership,
)

from .parent_notification_service import parent_notifications, serialize_parent_notification


# ==========================================
# NOTIFICATION INBOX
# ==========================================

@never_cache
@require_GET
def notification_list(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return error

    notifications = parent_notifications(
        membership
    )

    try:
        records, next_before = inbox_page(notifications, request.GET.get("before"))
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)

    return JsonResponse({
        "total_notifications": notifications.count(),
        "next_before": next_before,
        "unread_count": notifications.filter(
            is_read=False,
        ).count(),
        "notifications": [
            serialize_parent_notification(notification)
            for notification in records
        ],
    })


# ==========================================
# UNREAD NOTIFICATION COUNT
# ==========================================

@never_cache
@require_GET
def unread_notification_count(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return error

    count = parent_notifications(
        membership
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
def mark_notification_read(
    request,
    notification_id,
):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return error

    notifications = parent_notifications(
        membership
    )

    notification = notifications.filter(
        pk=notification_id,
    ).first()

    if notification is None:
        return JsonResponse(
            {
                "error": "Notification not found."
            },
            status=404,
        )

    notifications.filter(
        pk=notification_id,
        is_read=False,
    ).update(
        is_read=True,
        read_at=timezone.now(),
    )

    notification.refresh_from_db()

    return JsonResponse({
        "message": "Notification marked as read.",
        "notification": serialize_parent_notification(
            notification
        ),
    })


# ==========================================
# MARK ALL NOTIFICATIONS AS READ
# ==========================================

@never_cache
@require_POST
@csrf_protect
def mark_all_notifications_read(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return error

    notifications = parent_notifications(
        membership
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
