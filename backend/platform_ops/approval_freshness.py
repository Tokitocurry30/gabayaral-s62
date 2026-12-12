"""Check existing independent approvals without modifying historical records."""
from .access_service import active_role
from .models import PlatformRoleHistory


def current_admin_approval(reviewer_id, requester_id, approved_at):
    if not reviewer_id or reviewer_id == requester_id or approved_at is None:
        return False
    if not active_role(reviewer_id, "PLATFORM_ADMIN"):
        return False
    return not PlatformRoleHistory.objects.filter(
        assignment__user_id=reviewer_id, assignment__role="PLATFORM_ADMIN",
        action__in=("REVOKE_ADMIN", "REVOKE", "REACTIVATE"),
        created_at__gte=approved_at,
    ).exists()
