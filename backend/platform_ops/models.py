from django.conf import settings
from django.db import models


# ==========================================
# PLATFORM GOVERNANCE REQUESTS
# ==========================================

class GovernanceRequest(models.Model):

    class RequestType(models.TextChoices):

        WORKSPACE_DEACTIVATION = (
            "WORKSPACE_DEACTIVATION",
            "Workspace Deactivation",
        )

        WORKSPACE_RESTORATION = (
            "WORKSPACE_RESTORATION", "Workspace Restoration",
        )

        DEVELOPER_ACCESS = (
            "DEVELOPER_ACCESS",
            "Developer Access",
        )

        DEPLOYMENT = (
            "DEPLOYMENT",
            "Production Deployment",
        )

    class Status(models.TextChoices):

        PENDING = "PENDING", "Pending"

        APPROVED = "APPROVED", "Approved"

        REJECTED = "REJECTED", "Rejected"

        EXECUTED = "EXECUTED", "Executed"

        CANCELLED = "CANCELLED", "Cancelled"

    request_type = models.CharField(
        max_length=30,
        choices=RequestType.choices,
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="governance_requests",
    )

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="governance_requests",
    )

    requester_membership = models.ForeignKey(
        "schools.SchoolMembership",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="governance_requests",
    )

    prior_deactivation = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True,
        related_name="restoration_requests",
    )

    restoration_review = models.JSONField(default=dict, blank=True)
    release = models.ForeignKey('ReleaseCandidate', on_delete=models.PROTECT, null=True, blank=True, related_name='deployment_requests')
    deployment_validation = models.JSONField(default=dict, blank=True)

    title = models.CharField(max_length=255)

    reason = models.TextField()

    scope = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    resource = models.CharField(max_length=120, blank=True, default="")
    environment = models.CharField(max_length=30, blank=True, default="")
    requested_permissions = models.JSONField(default=list, blank=True)
    requested_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    priority = models.CharField(max_length=20, blank=True, default="")

    release_version = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_governance_requests",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    review_reason = models.TextField(
        blank=True,
        default="",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    executed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="executed_governance_requests",
    )

    executed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    execution_result = models.CharField(
        max_length=20,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [
            models.UniqueConstraint(fields=['release'], condition=models.Q(request_type='DEPLOYMENT', status__in=['PENDING','APPROVED','EXECUTED'], release__isnull=False), name='unique_live_release_deployment'),
            models.CheckConstraint(condition=models.Q(release__isnull=True) | models.Q(request_type='DEPLOYMENT'), name='release_only_for_deployment'),
            models.CheckConstraint(
                condition=(models.Q(request_type="WORKSPACE_RESTORATION", school__isnull=False, prior_deactivation__isnull=False) |
                           (~models.Q(request_type="WORKSPACE_RESTORATION") & models.Q(prior_deactivation__isnull=True))),
                name="restoration_requires_prior_deactivation",
            ),
            models.UniqueConstraint(
                fields=["school"],
                condition=models.Q(request_type="WORKSPACE_RESTORATION", status__in=["PENDING", "APPROVED"]),
                name="unique_open_restoration_request",
            ),

            models.CheckConstraint(
                condition=(
                    ~models.Q(
                        request_type="WORKSPACE_DEACTIVATION"
                    )
                    |
                    models.Q(
                        school__isnull=False,
                        requester_membership__isnull=False,
                    )
                ),
                name="workspace_request_requires_school",
            ),

            models.UniqueConstraint(
                fields=["school"],
                condition=models.Q(
                    request_type="WORKSPACE_DEACTIVATION",
                    status__in=["PENDING", "APPROVED"],
                ),
                name="unique_open_workspace_request",
            ),
        ]


# ==========================================
# GOVERNANCE HISTORY
# ==========================================

class GovernanceHistory(models.Model):

    governance_request = models.ForeignKey(
        GovernanceRequest,
        on_delete=models.PROTECT,
        related_name="history",
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="governance_actions",
    )

    actor_role = models.CharField(max_length=30)

    action = models.CharField(max_length=30)

    previous_status = models.CharField(
        max_length=20,
        blank=True,
        default="",
    )

    new_status = models.CharField(max_length=20)

    reason = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]


# ==========================================
# TECHNICAL ISSUE TRACKING
# ==========================================

class TechnicalIssue(models.Model):

    class Status(models.TextChoices):

        OPEN = "OPEN", "Open"

        IN_PROGRESS = "IN_PROGRESS", "In Progress"

        BLOCKED = "BLOCKED", "Blocked"

        RESOLVED = "RESOLVED", "Resolved"

        CLOSED = "CLOSED", "Closed"

    class Priority(models.TextChoices):

        LOW = "LOW", "Low"

        MEDIUM = "MEDIUM", "Medium"

        HIGH = "HIGH", "High"

        CRITICAL = "CRITICAL", "Critical"

    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_technical_issues",
    )

    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="assigned_technical_issues")
    assigned_at = models.DateTimeField(null=True, blank=True)
    component = models.CharField(max_length=120, blank=True, default="")
    external_reference = models.CharField(max_length=255, blank=True, default="")
    reproduction_steps = models.TextField(blank=True, default="")
    findings = models.TextField(blank=True, default="")
    due_at = models.DateTimeField(null=True, blank=True)

    title = models.CharField(max_length=255)

    description = models.TextField()

    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )

    resolution = models.TextField(
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]


class TechnicalIssueHistory(models.Model):

    issue = models.ForeignKey(
        TechnicalIssue,
        on_delete=models.PROTECT,
        related_name="history",
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )

    action = models.CharField(max_length=30, default="STATUS_UPDATE")
    previous_assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="previous_issue_assignments")
    new_assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="new_issue_assignments")
    previous_findings = models.TextField(blank=True, default="")
    new_findings = models.TextField(blank=True, default="")

    previous_status = models.CharField(max_length=20)

    new_status = models.CharField(max_length=20)

    reason = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

class DeveloperAccessGrant(models.Model):
    request = models.OneToOneField(GovernanceRequest, on_delete=models.PROTECT, related_name="access_grant")
    approved_permissions = models.JSONField(default=list)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="revoked_developer_grants")
    revocation_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class SecurityIncident(models.Model):
    """Provisional SH-03 case record, not an external monitoring alert."""
    title = models.CharField(max_length=255)
    component = models.CharField(max_length=120)
    severity = models.CharField(max_length=20, choices=TechnicalIssue.Priority.choices)
    description = models.TextField()
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='reported_security_incidents')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='assigned_security_incidents')
    status = models.CharField(max_length=30, default='OPEN', choices=[(s,s) for s in ('OPEN','ASSIGNED','FINDINGS_SUBMITTED','REMEDIATION_AUTHORIZED','VALIDATION_SUBMITTED','CLOSED')])
    findings = models.TextField(blank=True, default='')
    recommended_correction = models.TextField(blank=True, default='')
    risk = models.CharField(max_length=20, blank=True, default='')
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='authorized_incident_remediations')
    authorization_scope = models.TextField(blank=True, default='')
    validation = models.TextField(blank=True, default='')
    validation_passed = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class IncidentHistory(models.Model):
    incident = models.ForeignKey(SecurityIncident, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    actor_role = models.CharField(max_length=30)
    action = models.CharField(max_length=30)
    previous_status = models.CharField(max_length=30, blank=True)
    new_status = models.CharField(max_length=30)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class MaintenanceAnnouncement(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PUBLISHED = 'PUBLISHED', 'Published'
        RETIRED = 'RETIRED', 'Retired'

    title = models.CharField(max_length=255)
    message = models.TextField()
    category = models.CharField(max_length=32)
    audience = models.CharField(max_length=32)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_maintenance_announcements')
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    retired_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.CheckConstraint(condition=(models.Q(starts_at__isnull=True, ends_at__isnull=True) | models.Q(starts_at__isnull=False, ends_at__isnull=False, ends_at__gt=models.F('starts_at'))), name='platform_notice_valid_window')]


class MaintenanceHistory(models.Model):
    announcement = models.ForeignKey(MaintenanceAnnouncement, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    actor_role = models.CharField(max_length=32, default='PLATFORM_ADMIN')
    action = models.CharField(max_length=32)
    previous_status = models.CharField(max_length=16, blank=True)
    new_status = models.CharField(max_length=16)
    reason = models.TextField()
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class BackupRecord(models.Model):
    """Administrator-reported observation; not a provider verification."""
    reference = models.CharField(max_length=120, unique=True)
    environment = models.CharField(max_length=32)
    outcome = models.CharField(max_length=16, choices=[('SUCCESS','Success'),('FAILED','Failed')])
    observed_at = models.DateTimeField()
    evidence_reference = models.CharField(max_length=255)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class RecoveryRecord(models.Model):
    backup = models.ForeignKey(BackupRecord, null=True, blank=True, on_delete=models.PROTECT)
    concern = models.CharField(max_length=255)
    environment = models.CharField(max_length=32)
    priority = models.CharField(max_length=20, choices=TechnicalIssue.Priority.choices)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_recoveries')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='assigned_recoveries')
    status = models.CharField(max_length=32, default='ASSIGNED')
    plan = models.TextField(blank=True, default='')
    integrity_validation_plan = models.TextField(blank=True, default='')
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='authorized_recoveries')
    authorized_at = models.DateTimeField(null=True, blank=True)
    execution_reference = models.CharField(max_length=255, blank=True, default='')
    validation = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class RecoveryHistory(models.Model):
    recovery = models.ForeignKey(RecoveryRecord, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    actor_role = models.CharField(max_length=32)
    action = models.CharField(max_length=32)
    previous_status = models.CharField(max_length=32, blank=True)
    new_status = models.CharField(max_length=32)
    reason = models.TextField()
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class PlatformNoticeRead(models.Model):
    """Read state for published platform maintenance notices, isolated per role."""
    assignment = models.ForeignKey('accounts.PlatformRoleAssignment', on_delete=models.PROTECT)
    announcement = models.ForeignKey(MaintenanceAnnouncement, on_delete=models.PROTECT)
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['assignment', 'announcement'], name='unique_platform_notice_read')]


class PlatformRoleHistory(models.Model):
    assignment = models.ForeignKey('accounts.PlatformRoleAssignment', on_delete=models.PROTECT, related_name='authorization_history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    actor_role = models.CharField(max_length=30, default='PLATFORM_ADMIN')
    action = models.CharField(max_length=30)
    previous_active = models.BooleanField(default=False)
    new_active = models.BooleanField()
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    previous_senior = models.BooleanField(null=True, blank=True)
    new_senior = models.BooleanField(null=True, blank=True)
    prior_revocation = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='reactivation_records')
    security_clearance = models.TextField(blank=True, default='')


class ConfigurationProposal(models.Model):
    area = models.CharField(max_length=32)
    reference = models.CharField(max_length=120, blank=True)
    proposed_change = models.TextField()
    reason = models.TextField()
    status = models.CharField(max_length=16, default='PENDING', choices=[('PENDING','Pending'),('APPROVED','Approved'),('REJECTED','Rejected')])
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='configuration_proposals')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name='reviewed_configuration_proposals')
    review_reason = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ConfigurationHistory(models.Model):
    proposal = models.ForeignKey(ConfigurationProposal, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    actor_role = models.CharField(max_length=32, default='PLATFORM_ADMIN')
    action = models.CharField(max_length=32)
    previous_status = models.CharField(max_length=16, blank=True)
    new_status = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)


class PlatformEventNotice(models.Model):
    """Per-role receipt for a newly recorded platform workflow event."""
    assignment = models.ForeignKey('accounts.PlatformRoleAssignment', on_delete=models.PROTECT)
    source = models.CharField(max_length=32)
    history_id = models.PositiveBigIntegerField()
    action = models.CharField(max_length=32)
    created_at = models.DateTimeField()
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['assignment','source','history_id'], name='unique_platform_event_notice')]
        indexes = [models.Index(fields=['assignment','read_at','created_at'], name='platform_event_inbox_idx')]


class CodeChange(models.Model):
    reference = models.CharField(max_length=120, unique=True)
    description = models.TextField()
    component = models.CharField(max_length=120)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='owned_code_changes')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name='reviewed_code_changes')
    status = models.CharField(max_length=20, default='DRAFT', choices=[(x,x) for x in ['DRAFT','UNDER_REVIEW','RETURNED','ACCEPTED']])
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=~models.Q(owner=models.F('reviewer')), name='qa_independent_reviewer')]


class QualityAssuranceRecord(models.Model):
    change = models.ForeignKey(CodeChange, on_delete=models.PROTECT, related_name='tests')
    revision = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    test_type = models.CharField(max_length=20)
    result = models.CharField(max_length=10)
    environment = models.CharField(max_length=20)
    findings = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class CodeChangeHistory(models.Model):
    change = models.ForeignKey(CodeChange, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    revision = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class ReleaseCandidate(models.Model):
    reference = models.CharField(max_length=120, unique=True)
    version = models.CharField(max_length=100, unique=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='release_candidates')
    change = models.ForeignKey(CodeChange, on_delete=models.PROTECT, related_name='release_candidates')
    change_revision = models.PositiveIntegerField()
    target_environment = models.CharField(max_length=20, choices=[(x,x) for x in ['TESTING','STAGING','PRODUCTION']])
    validation_environment = models.CharField(max_length=20)
    evidence = models.ManyToManyField(QualityAssuranceRecord, related_name='release_candidates')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='reviewed_release_candidates')
    description = models.TextField()
    testing_summary = models.TextField()
    deployment_plan = models.TextField()
    rollback_plan = models.TextField()
    status = models.CharField(max_length=20, default='PREPARED', choices=[(x,x) for x in ['PREPARED','WITHDRAWN']])
    created_at = models.DateTimeField(auto_now_add=True)


class ReleaseHistory(models.Model):
    release = models.ForeignKey(ReleaseCandidate, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    reason = models.TextField()
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class RollbackRecord(models.Model):
    deployment = models.ForeignKey(GovernanceRequest, on_delete=models.PROTECT, related_name='rollbacks')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='requested_rollbacks')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name='reviewed_rollbacks')
    reason = models.TextField()
    plan = models.TextField()
    status = models.CharField(max_length=24, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['deployment'], condition=models.Q(status__in=['PENDING','APPROVED','RESULT_RECORDED','VALIDATED']), name='unique_active_deployment_rollback')]


class RollbackHistory(models.Model):
    rollback = models.ForeignKey(RollbackRecord, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=24)
    notes = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class IntegrationRecord(models.Model):
    reference = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    purpose = models.CharField(max_length=500)
    availability = models.CharField(max_length=20, choices=[(v,v) for v in ('UNKNOWN','AVAILABLE','UNAVAILABLE')], default='UNKNOWN')
    status = models.CharField(max_length=20, choices=[(v,v) for v in ('UNKNOWN','OPERATIONAL','DEGRADED','FAILED')], default='UNKNOWN')
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class TechnicalMaintenanceRequest(models.Model):
    maintenance_type = models.CharField(max_length=20, choices=[(v,v) for v in ('DATABASE','INTEGRATION','MIGRATION')])
    environment = models.CharField(max_length=20)
    priority = models.CharField(max_length=10)
    integration = models.ForeignKey(IntegrationRecord, null=True, blank=True, on_delete=models.PROTECT)
    migration_reference = models.CharField(max_length=120, blank=True)
    access_requirement = models.CharField(max_length=500)
    description = models.TextField()
    safeguards = models.TextField()
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='technical_maintenance_requests')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name='reviewed_technical_maintenance_requests')
    status = models.CharField(max_length=20, default='PENDING', choices=[(v,v) for v in ('PENDING','APPROVED','REJECTED','CANCELLED')])
    created_at = models.DateTimeField(auto_now_add=True)


class TechnicalMaintenanceHistory(models.Model):
    maintenance = models.ForeignKey(TechnicalMaintenanceRequest, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=30)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class TechnicalDocument(models.Model):
    reference = models.CharField(max_length=100, unique=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='technical_documents')
    created_at = models.DateTimeField(auto_now_add=True)


class TechnicalDocumentRevision(models.Model):
    document = models.ForeignKey(TechnicalDocument, on_delete=models.PROTECT, related_name='revisions')
    version = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=30)
    technical_summary = models.TextField()
    related_record_type = models.CharField(max_length=30, blank=True)
    related_record_id = models.PositiveBigIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, default='DRAFT')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name='reviewed_technical_documents')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['document','version'], name='unique_technical_doc_version')]


class TechnicalDocumentHistory(models.Model):
    revision = models.ForeignKey(TechnicalDocumentRevision, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=30)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
