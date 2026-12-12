import django

from django.db import connection, DatabaseError

from django.contrib.auth import get_user_model

from django.utils import timezone

from accounts.models import PlatformRoleAssignment

from schools.models import (
    School,
    SchoolMembership,
    SchoolRegistrationRequest,
)

from .permissions import serialize_platform_user
from .models import (
    GovernanceRequest, DeveloperAccessGrant, SecurityIncident,
    MaintenanceAnnouncement, BackupRecord, RecoveryRecord, ConfigurationProposal,
    GovernanceHistory, TechnicalIssueHistory, IncidentHistory, MaintenanceHistory,
    RecoveryHistory, PlatformRoleHistory, ConfigurationHistory, TechnicalIssue,
)
from .access_service import grant_is_active
from .release_views import release_scope, current_validation
from .database_maintenance_views import scope as maintenance_scope
from .models import CodeChange, RollbackRecord, TechnicalDocument, TechnicalDocumentRevision
from django.db.models import Q, OuterRef, Subquery
from .account_views import unread_count
from .audit_views import SOURCES as AUDIT_SOURCES, history_rows


# ==========================================
# DATABASE HEALTH CHECK
# ==========================================

def database_health():

    try:

        with connection.cursor() as cursor:

            cursor.execute("SELECT 1")

            cursor.fetchone()

        return "OPERATIONAL"

    except DatabaseError:

        return "UNAVAILABLE"


def get_service_health():
    """Request-local probes, not external monitoring or uptime guarantees."""
    db_status = database_health()
    return {
        "platform_health": "UNKNOWN" if db_status == "OPERATIONAL" else "UNAVAILABLE",
        "provider_connected": False,
        "last_checked_at": timezone.now().isoformat(),
        "components": [
            {"component": "backend", "status": "OPERATIONAL", "source": "CURRENT_REQUEST"},
            {"component": "database", "status": db_status, "source": "SELECT_1"},
            *[{"component": name, "status": "UNKNOWN", "source": None}
              for name in ("email", "ai", "storage", "deployment", "backup", "monitoring")],
        ],
        "alerts": None,
        "monitoring_status": "UNAVAILABLE",
    }


# ==========================================
# PLATFORM ADMINISTRATOR DASHBOARD
# ==========================================

def get_platform_admin_dashboard(assignment):

    User = get_user_model()

    schools = School.objects.all()

    memberships = SchoolMembership.objects.all()

    roles = PlatformRoleAssignment.objects.filter(
        is_active=True,
        user__is_active=True,
    )

    health = get_service_health()
    db_status = next(c["status"] for c in health["components"] if c["component"] == "database")
    pending = GovernanceRequest.objects.filter(status=GovernanceRequest.Status.PENDING)
    pending_by_type = {kind: pending.filter(request_type=kind).count()
                       for kind in GovernanceRequest.RequestType.values}
    registrations = SchoolRegistrationRequest.objects.filter(status=SchoolRegistrationRequest.Status.PENDING).count()
    configuration_pending = ConfigurationProposal.objects.filter(status="PENDING").count()
    remediation_reviews = SecurityIncident.objects.filter(status="FINDINGS_SUBMITTED").count()
    incident_validation_reviews = SecurityIncident.objects.filter(status="VALIDATION_SUBMITTED").count()
    recovery_reviews = RecoveryRecord.objects.filter(status="PLAN_SUBMITTED").count()
    extra_attention = [
        ("CONFIGURATION_PROPOSAL", configuration_pending),
        ("INCIDENT_REMEDIATION_REVIEW", remediation_reviews),
        ("INCIDENT_VALIDATION_REVIEW", incident_validation_reviews),
        ("RECOVERY_PLAN_REVIEW", recovery_reviews),
    ]
    pending_total = sum(pending_by_type.values()) + registrations + sum(n for _, n in extra_attention)
    now = timezone.now()
    grants = DeveloperAccessGrant.objects.filter(revoked_at__isnull=True, expires_at__gt=now).select_related("request")
    active_grants = sum(grant_is_active(g) for g in grants.iterator())
    incidents = SecurityIncident.objects.exclude(status="CLOSED")
    maintenance = MaintenanceAnnouncement.objects.filter(status="PUBLISHED", published_at__lte=now)
    backups = BackupRecord.objects.all()
    latest_backup = backups.order_by("-observed_at", "-pk").first()
    audit_counts = {source: history_rows(source).count() for source in AUDIT_SOURCES}
    return {
        "summary": {
            "platform_health": health["platform_health"],
            "workspaces": schools.count(),
            "accounts": roles.values("user_id").distinct().count(),
            "pending_actions": pending_total,
        },
        "service_health": health,
        "needs_attention": [
            {"type": kind, "count": count} for kind, count in
            [*pending_by_type.items(), ("SCHOOL_REGISTRATION", registrations), *extra_attention] if count
        ],
        "operations": {"deployment_pending": pending_by_type["DEPLOYMENT"],
                       "maintenance": maintenance.count(), "backup_recovery": RecoveryRecord.objects.exclude(status="CLOSED").count(),
                       "maintenance_details": {"drafts": MaintenanceAnnouncement.objects.filter(status="DRAFT").count(),
                                               "published": maintenance.count(),
                                               "active_window": maintenance.filter(starts_at__lte=now, ends_at__gt=now).count()},
                       "backup_details": {"observations": backups.count(), "failed_observations": backups.filter(outcome="FAILED").count(),
                                          "latest_observation": {"outcome": latest_backup.outcome, "observed_at": latest_backup.observed_at.isoformat()} if latest_backup else None,
                                          "live_status": "UNKNOWN", "provider_connected": False},
                       "recovery_details": {"awaiting_review": recovery_reviews,
                                            "approved_plans": RecoveryRecord.objects.filter(status="PLAN_APPROVED").count(),
                                            "validation_submitted": RecoveryRecord.objects.filter(status="VALIDATION_SUBMITTED").count()}},
        "governance": {"pending_by_type": pending_by_type,
                       "pending_school_registrations": registrations,
                       "audit_events": sum(audit_counts.values()), "audit_by_source": audit_counts,
                       "security_alerts": None, "open_security_incidents": incidents.count(),
                       "active_access_grants": active_grants,
                       "pending_configuration_proposals": configuration_pending,
                       "approved_restorations": GovernanceRequest.objects.filter(request_type="WORKSPACE_RESTORATION", status="APPROVED").count()},
        "account": {"user": serialize_platform_user(assignment), "unread_notifications": unread_count(assignment)},
        "role": "PLATFORM_ADMIN",

        "user": serialize_platform_user(assignment),

        "statistics": {

            "total_schools": schools.count(),

            "active_schools": schools.filter(
                is_active=True,
            ).count(),

            "inactive_schools": schools.filter(
                is_active=False,
            ).count(),

            "total_users": User.objects.count(),

            "active_users": User.objects.filter(
                is_active=True,
            ).count(),

            "total_school_memberships": (
                memberships.count()
            ),

            "active_school_memberships": (
                memberships.filter(
                    status=SchoolMembership.Status.ACTIVE,
                ).count()
            ),

            "platform_administrators": roles.filter(
                role="PLATFORM_ADMIN",
            ).count(),

            "platform_developers": roles.filter(
                role="PLATFORM_DEVELOPER",
            ).count(),
        },

        "system_status": {

            "backend": "OPERATIONAL",

            "database": db_status,

            "checked_at": timezone.now().isoformat(),
        },

        "recent_schools": [

            {
                "id": school.pk,

                "name": school.name,

                "code": school.code,

                "is_active": school.is_active,

                "created_at": school.created_at.isoformat(),
            }

            for school in schools.order_by(
                "-created_at",
                "-pk",
            )[:10]
        ],
    }


# ==========================================
# PLATFORM DEVELOPER DASHBOARD
# ==========================================

def get_platform_developer_dashboard(assignment):

    # Match the S5C.1 issue directory's post-reactivation scope.
    user_id = assignment.user_id
    issues = TechnicalIssue.objects.filter(assigned_to_id=user_id)
    reactivated = PlatformRoleHistory.objects.filter(
        assignment=assignment, action="REACTIVATE"
    ).order_by("-created_at", "-pk").first()
    if reactivated:
        issues = issues.filter(assigned_at__gt=reactivated.created_at)
    requests = GovernanceRequest.objects.filter(requested_by_id=user_id,
        request_type__in=["DEVELOPER_ACCESS", "DEPLOYMENT"])
    access = requests.filter(request_type="DEVELOPER_ACCESS")
    incidents = SecurityIncident.objects.filter(assigned_to_id=user_id).exclude(status="CLOSED")
    recoveries = RecoveryRecord.objects.filter(assigned_to_id=user_id).exclude(status="CLOSED")
    grants = DeveloperAccessGrant.objects.filter(request__requested_by_id=user_id,
        revoked_at__isnull=True, expires_at__gt=timezone.now()).select_related("request")
    active_grants = [g for g in grants if grant_is_active(g)]
    releases = release_scope(assignment.user)
    changes = CodeChange.objects.filter(Q(owner_id=user_id) | Q(reviewer_id=user_id))
    documents = TechnicalDocument.objects.filter(owner_id=user_id)
    if reactivated:
        changes = changes.filter(created_at__gt=reactivated.created_at)
        documents = documents.filter(created_at__gt=reactivated.created_at)
    latest_revision = TechnicalDocumentRevision.objects.filter(document_id=OuterRef('document_id')).order_by('-version').values('pk')[:1]
    revisions = TechnicalDocumentRevision.objects.filter(document__in=documents,pk=Subquery(latest_revision))
    rollbacks = RollbackRecord.objects.filter(requested_by_id=user_id,deployment__release__in=releases)
    maintenance = maintenance_scope(assignment.user,False)
    active_issues = issues.exclude(status__in=["RESOLVED", "CLOSED"])
    # Only own request activity and currently visible issue history; no free-text reasons.
    activity = [{"source": "TECHNICAL_ISSUE", "target_id": h.issue_id,
                 "action": h.action, "status": h.new_status, "created_at": h.created_at}
                for h in TechnicalIssueHistory.objects.filter(issue__in=issues).order_by("-created_at", "-pk")[:10]]
    activity += [{"source": "GOVERNANCE", "target_id": h.governance_request_id,
                  "action": h.action, "status": h.new_status, "created_at": h.created_at}
                 for h in GovernanceHistory.objects.filter(governance_request__in=requests).order_by("-created_at", "-pk")[:10]]
    activity.sort(key=lambda h: h["created_at"], reverse=True)
    for h in activity:
        h["created_at"] = h["created_at"].isoformat()
    db_status = database_health()

    return {
        "summary": {"assigned_issues": issues.count(),
                    "in_progress": issues.filter(status="IN_PROGRESS").count(),
                    "release_candidates": release_scope(assignment.user).filter(status="PREPARED").count(),
                    "access_requests": access.filter(status="PENDING").count()},
        "work_queue": [{"id": i.pk, "reference": f"ISS-{i.pk}", "title": i.title,
                        "component": i.component, "priority": i.priority, "status": i.status,
                        "due_at": i.due_at.isoformat() if i.due_at else None}
                       for i in active_issues.order_by("-updated_at", "-pk")[:10]],
        "environment_access": [{"id": g.pk, "resource": g.request.resource,
                                 "environment": g.request.environment,
                                 "permissions": g.approved_permissions,
                                 "expires_at": g.expires_at.isoformat()}
                                for g in active_grants],
        "recent_activity": activity[:10],
        "statistics": {"open_issues": issues.filter(status="OPEN").count(),
                       "blocked_issues": issues.filter(status="BLOCKED").count(),
                       "completed_issues": issues.filter(status__in=["RESOLVED", "CLOSED"]).count(),
                       "pending_deployments": requests.filter(request_type="DEPLOYMENT", status="PENDING").count(),
                       "active_access_grants": len(active_grants),
                       "open_security_incidents": incidents.count(),
                       "open_recovery_cases": recoveries.count(),
                       "code_changes_under_review": changes.filter(status="UNDER_REVIEW").count(),
                       "validated_release_candidates": sum(current_validation(r)=="VALIDATED" for r in releases.filter(status="PREPARED").select_related("change")),
                       "pending_rollbacks": rollbacks.filter(status="PENDING").count(),
                       "pending_maintenance_requests": maintenance.filter(status="PENDING").count(),
                       "documentation_under_review": revisions.filter(status="SUBMITTED").count(),
                       "published_documentation": revisions.filter(status="PUBLISHED").count()},
        "account": {"user": serialize_platform_user(assignment),
                    "unread_notifications": unread_count(assignment)},
        "role": "PLATFORM_DEVELOPER",

        "user": serialize_platform_user(assignment),

        "system_status": {

            "backend": "OPERATIONAL",

            "database": db_status,

            "framework": "Django",

            "framework_version": django.get_version(),

            "database_engine": connection.vendor,

            "checked_at": timezone.now().isoformat(),
        },

        "permissions": {

            "can_view_system_status": True,

            "can_request_scoped_access": True,

            "can_request_deployment": True,

            "can_approve_own_access": False,

            "can_approve_own_deployment": False,

            "has_unrestricted_academic_access": False,
        },
    }
