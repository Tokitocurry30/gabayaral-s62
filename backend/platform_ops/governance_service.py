from django.utils import timezone

from .models import (
    GovernanceRequest,
    GovernanceHistory,
)


def valid_text(value, max_length):

    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value.strip()) <= max_length
    )


def serialize_governance_request(record):

    return {

        "id": record.pk,

        "request_type": record.request_type,

        "title": record.title,

        "reason": record.reason,

        "scope": record.scope,
        "resource": record.resource,
        "environment": record.environment,
        "requested_permissions": record.requested_permissions,
        "requested_duration_minutes": record.requested_duration_minutes,
        "priority": record.priority,

        "release_version": record.release_version,
        "release_id": record.release_id,
        "deployment_validation": record.deployment_validation,
        "execution_mode": "MANUAL_RECORD" if record.request_type == "DEPLOYMENT" else None,

        "status": record.status,

        "school_id": record.school_id,

        "prior_deactivation_id": record.prior_deactivation_id,

        "school": (
            record.school.name
            if record.school else None
        ),

        "requested_by": (
            record.requested_by.get_full_name()
            or record.requested_by.email
        ),

        "reviewed_by": (
            record.reviewed_by.email
            if record.reviewed_by else None
        ),

        "review_reason": record.review_reason,

        "reviewed_at": (
            record.reviewed_at.isoformat()
            if record.reviewed_at else None
        ),

        "expires_at": (
            record.expires_at.isoformat()
            if record.expires_at else None
        ),

        "authorization_expired": (
            record.expires_at is not None
            and record.expires_at <= timezone.now()
        ),

        "executed_at": (
            record.executed_at.isoformat()
            if record.executed_at else None
        ),

        "execution_result": record.execution_result,

        "created_at": record.created_at.isoformat(),
    }


def record_governance_action(
    record,
    actor,
    actor_role,
    action,
    previous_status,
    reason,
):

    return GovernanceHistory.objects.create(

        governance_request=record,

        actor=actor,

        actor_role=actor_role,

        action=action,

        previous_status=previous_status,

        new_status=record.status,

        reason=reason,
    )


def serialize_issue(issue):

    return {

        "id": issue.pk,

        "title": issue.title,

        "description": issue.description,

        "priority": issue.priority,

        "status": issue.status,

        "resolution": issue.resolution,

        "reported_by": issue.reported_by.email,

        "created_at": issue.created_at.isoformat(),

        "updated_at": issue.updated_at.isoformat(),
    }