"""Provisional, deny-by-default grant foundation. Never grants Django/admin or academic access."""
import re
from datetime import timedelta
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from accounts.models import PlatformRoleAssignment
from .models import DeveloperAccessGrant, PlatformRoleHistory

# Only symbolic scopes; future resource handlers must explicitly opt in.
ENVIRONMENTS = {"DEVELOPMENT", "TESTING", "STAGING", "PRODUCTION"}
PERMISSIONS = {"READ"}  # provisional safe minimum; no execution privileges
PRIORITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
MAX_MINUTES = 1440  # provisional ceiling, not an automatic expiry

def valid_permissions(value):
    return (isinstance(value, list) and bool(value) and
            all(isinstance(x, str) and x in PERMISSIONS for x in value) and
            len(set(value)) == len(value))

def validate_access_request(data):
    resource = data.get("resource")
    env = data.get("environment")
    permissions = data.get("requested_permissions")
    duration = data.get("requested_duration_minutes")
    priority = data.get("priority")
    if not (isinstance(resource, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,119}", resource)
            and isinstance(env, str) and env in ENVIRONMENTS
            and valid_permissions(permissions) and type(duration) is int
            and 1 <= duration <= MAX_MINUTES and isinstance(priority, str) and priority in PRIORITIES):
        return None
    return dict(resource=resource, environment=env, requested_permissions=permissions,
                requested_duration_minutes=duration, priority=priority)

def active_role(user_id, role):
    return PlatformRoleAssignment.objects.filter(user_id=user_id, user__is_active=True, role=role, is_active=True).exists()

def current_developer_request(record):
    """Fresh authorization requires a new request; historical reads are unchanged."""
    if not active_role(record.requested_by_id, "PLATFORM_DEVELOPER"):
        return False
    return not PlatformRoleHistory.objects.filter(
        assignment__user_id=record.requested_by_id,
        assignment__role="PLATFORM_DEVELOPER", action="REACTIVATE",
        created_at__gte=record.created_at,
    ).exists()

def validate_approval(record, data):
    fields = validate_access_request({k: getattr(record, k) for k in (
        "resource", "environment", "requested_permissions", "requested_duration_minutes", "priority")})
    if not fields or not current_developer_request(record):
        return None
    permissions = data.get("approved_permissions")
    if not valid_permissions(permissions) or not set(permissions).issubset(record.requested_permissions):
        return None
    # Approver cannot change requested resource/environment implicitly.
    if any(k in data and data[k] != getattr(record, k) for k in ("resource", "environment")):
        return None
    try:
        expiry = parse_datetime(data["expires_at"]) if isinstance(data.get("expires_at"), str) else None
    except (ValueError, OverflowError):
        return None
    now = timezone.now()
    if expiry is None or timezone.is_naive(expiry) or not now < expiry <= now + timedelta(minutes=record.requested_duration_minutes):
        return None
    return dict(approved_permissions=permissions, expires_at=expiry)

def grant_is_active(grant):
    r = grant.request
    return (r.request_type == "DEVELOPER_ACCESS" and r.status == "APPROVED" and
            r.reviewed_by_id is not None and r.reviewed_by_id != r.requested_by_id and
            bool(r.resource) and r.environment in ENVIRONMENTS and
            valid_permissions(grant.approved_permissions) and valid_permissions(r.requested_permissions) and
            set(grant.approved_permissions).issubset(r.requested_permissions) and
            grant.revoked_at is None and grant.expires_at > timezone.now() and
            r.expires_at == grant.expires_at and current_developer_request(r) and
            active_role(r.reviewed_by_id, "PLATFORM_ADMIN"))

def has_scoped_access(user, *, resource, environment, permission):
    """Caller must supply server-defined exact scope, never trust client-selected scope.
    Recheck inside the protected operation; no protected resource handler is enabled by this package.
    """
    if not user.is_authenticated or not user.is_active or permission not in PERMISSIONS:
        return False
    grants = DeveloperAccessGrant.objects.select_related("request").filter(
        request__requested_by_id=user.pk, request__resource=resource,
        request__environment=environment, revoked_at__isnull=True, expires_at__gt=timezone.now())
    return any(grant_is_active(g) and permission in g.approved_permissions for g in grants)
