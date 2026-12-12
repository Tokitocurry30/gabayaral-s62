"""Generate generic, role-scoped notices from committed workflow history writes.
Receipts participate in the caller's transaction; no external delivery occurs.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import PlatformRoleAssignment
from .models import GovernanceHistory, IncidentHistory, RecoveryHistory, PlatformRoleHistory, PlatformEventNotice

ADMIN = 'PLATFORM_ADMIN'
DEV = 'PLATFORM_DEVELOPER'

@receiver(post_save, sender=GovernanceHistory)
@receiver(post_save, sender=IncidentHistory)
@receiver(post_save, sender=RecoveryHistory)
@receiver(post_save, sender=PlatformRoleHistory)
def notify_history(sender, instance, created, raw=False, using='default', **kwargs):
    if not created or raw:
        return
    assignments = PlatformRoleAssignment.objects.using(using).filter(user__is_active=True, is_active=True)
    admin = assignments.filter(role=ADMIN).exclude(user_id=instance.actor_id)
    if sender is GovernanceHistory:
        obj = instance.governance_request
        source = 'GOVERNANCE'
        if obj.request_type in ('DEVELOPER_ACCESS','DEPLOYMENT'):
            recipients = admin if instance.actor_role == DEV else assignments.filter(role=DEV,user_id=obj.requested_by_id)
        elif obj.request_type in ('WORKSPACE_DEACTIVATION','WORKSPACE_RESTORATION'):
            recipients = admin
        else:
            return
    elif sender is IncidentHistory:
        source = 'SECURITY_INCIDENT'
        recipients = admin if instance.actor_role == DEV else assignments.filter(role=DEV,user_id=instance.incident.assigned_to_id)
    elif sender is RecoveryHistory:
        source = 'RECOVERY'
        recipients = admin if instance.actor_role == DEV else assignments.filter(role=DEV,user_id=instance.recovery.assigned_to_id)
    else:
        source = 'ROLE_AUTHORIZATION'
        # Revoked users cannot read a role inbox. Preserve the receipt for history,
        # but suppress it in the API until the role is active again.
        recipients = PlatformRoleAssignment.objects.using(using).filter(pk=instance.assignment_id)
    PlatformEventNotice.objects.using(using).bulk_create([
        PlatformEventNotice(assignment_id=pk,source=source,history_id=instance.pk,action=instance.action,created_at=instance.created_at)
        for pk in recipients.values_list('pk',flat=True)
    ],ignore_conflicts=True)

# Technical workflow receipts are generic; no confidential record contents are copied.
from django.db.models import Exists, OuterRef, Q
from .models import (TechnicalIssueHistory, CodeChangeHistory, ReleaseHistory,
                     RollbackHistory, TechnicalMaintenanceHistory, TechnicalDocumentHistory)

@receiver(post_save, sender=TechnicalIssueHistory)
@receiver(post_save, sender=CodeChangeHistory)
@receiver(post_save, sender=ReleaseHistory)
@receiver(post_save, sender=RollbackHistory)
@receiver(post_save, sender=TechnicalMaintenanceHistory)
@receiver(post_save, sender=TechnicalDocumentHistory)
def notify_technical_history(sender, instance, created, raw=False, using='default', **kwargs):
    if not created or raw:
        return
    if sender is TechnicalIssueHistory:
        source, obj = 'TECHNICAL_ISSUE', instance.issue
        users, cutoff = [obj.assigned_to_id], obj.assigned_at
    elif sender is CodeChangeHistory:
        source, obj = 'CODE_CHANGE', instance.change
        users, cutoff = [obj.owner_id, obj.reviewer_id], obj.created_at
    elif sender is ReleaseHistory:
        source, obj = 'RELEASE', instance.release
        users, cutoff = [obj.owner_id], obj.created_at
    elif sender is RollbackHistory:
        source, obj = 'ROLLBACK', instance.rollback
        users, cutoff = [obj.requested_by_id], obj.deployment.release.created_at if obj.deployment.release_id else None
    elif sender is TechnicalMaintenanceHistory:
        source, obj = 'TECHNICAL_MAINTENANCE', instance.maintenance
        users, cutoff = [obj.requested_by_id], obj.created_at
    else:
        source, obj = 'TECHNICAL_DOCUMENT', instance.revision.document
        users, cutoff = [obj.owner_id], obj.created_at
    assignments = PlatformRoleAssignment.objects.using(using).filter(is_active=True,user__is_active=True).exclude(user_id=instance.actor_id)
    admins = assignments.filter(role=ADMIN)
    developers = assignments.filter(role=DEV,user_id__in=[u for u in users if u is not None])
    if cutoff is None:
        developers = developers.none()
    else:
        developers = developers.annotate(stale=Exists(PlatformRoleHistory.objects.using(using).filter(assignment_id=OuterRef('pk'),action='REACTIVATE',created_at__gte=cutoff))).filter(stale=False)
    ids = set(admins.values_list('pk',flat=True)) | set(developers.values_list('pk',flat=True))
    PlatformEventNotice.objects.using(using).bulk_create([
        PlatformEventNotice(assignment_id=pk,source=source,history_id=instance.pk,action=instance.action,created_at=instance.created_at)
        for pk in ids], ignore_conflicts=True)
