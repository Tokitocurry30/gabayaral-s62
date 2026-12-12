
import hashlib

from django.db import transaction

from schools.models import (
    SchoolMembership,
    SchoolRoleAssignment,
)

from .models import SchoolAdminNotification


def school_admin_recipients(school_id):
    """
    Return active School Administrator memberships
    belonging to the specified active school.
    """

    return SchoolMembership.objects.filter(
        school_id=school_id,
        school__is_active=True,
        status=SchoolMembership.Status.ACTIVE,
        user__is_active=True,
        role_assignments__role=(
            SchoolRoleAssignment.Role.SCHOOL_ADMIN
        ),
        role_assignments__is_active=True,
    ).distinct()


@transaction.atomic
def notify_school_admins(
    *,
    school_id,
    title,
    message,
    category,
    idempotency_key,
    related_type="",
    related_id=None,
):
    """
    Create one notification per active School Admin.

    Notifications are isolated by school and recipient.
    Repeated event delivery does not create duplicates.
    """

    if not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("A valid idempotency key is required.")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("A notification title is required.")

    if not isinstance(message, str) or not message.strip():
        raise ValueError("A notification message is required.")

    if not isinstance(category, str) or not category.strip():
        raise ValueError("A notification category is required.")

    created_count = 0

    recipients = school_admin_recipients(school_id)

    for recipient in recipients.iterator():

        recipient_key = hashlib.sha256(
            f"{idempotency_key}:{recipient.pk}".encode("utf-8")
        ).hexdigest()

        notification, created = (
            SchoolAdminNotification.objects.get_or_create(
                idempotency_key=f"sa:{recipient_key}",
                defaults={
                    "recipient": recipient,
                    "title": title.strip()[:255],
                    "message": message.strip(),
                    "category": category.strip()[:40],
                    "related_type": related_type[:60],
                    "related_id": related_id,
                },
            )
        )

        if created:
            created_count += 1

    return created_count


def school_admin_notifications(membership):
    """
    Return only notifications belonging to the
    authenticated School Administrator membership.
    """

    return SchoolAdminNotification.objects.filter(
        recipient=membership,
        recipient__school_id=membership.school_id,
        recipient__school__is_active=True,
    ).order_by(
        "-created_at",
        "-pk",
    )
