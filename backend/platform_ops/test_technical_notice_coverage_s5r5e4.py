"""Regression coverage for the existing technical-history notification fanout.
Fixtures exercise signals directly, not workflow authorization endpoints.
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import (
    TechnicalIssue, TechnicalIssueHistory, CodeChange, CodeChangeHistory,
    ReleaseCandidate, ReleaseHistory, GovernanceRequest, RollbackRecord,
    RollbackHistory, TechnicalMaintenanceRequest, TechnicalMaintenanceHistory,
    PlatformEventNotice, PlatformRoleHistory,
)


class TechnicalNoticeCoverageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin', 'PLATFORM_ADMIN'), ('peer', 'PLATFORM_ADMIN'),
                           ('dev', 'PLATFORM_DEVELOPER'), ('reviewer', 'PLATFORM_DEVELOPER'),
                           ('other', 'PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5r5e4.example.invalid', password='TestPassword!123')
            setattr(cls, name, user)
            setattr(cls, name + '_role', PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True))
        cls.issue = TechnicalIssue.objects.create(reported_by=cls.dev, assigned_to=cls.dev, assigned_at=timezone.now(), title='Private title', description='Private details')
        cls.change = CodeChange.objects.create(reference='CHANGE-E4', description='Private details', component='API', owner=cls.dev, reviewer=cls.reviewer)
        cls.release = ReleaseCandidate.objects.create(reference='REL-E4', version='e4.1', owner=cls.dev, change=cls.change, change_revision=1, target_environment='TESTING', validation_environment='TESTING', reviewed_by=cls.reviewer, description='Private details', testing_summary='Private tests', deployment_plan='Private plan', rollback_plan='Private plan')
        cls.deployment = GovernanceRequest.objects.create(request_type='DEPLOYMENT', requested_by=cls.dev, release=cls.release, title='Private title', reason='Private details')
        cls.rollback = RollbackRecord.objects.create(deployment=cls.deployment, requested_by=cls.dev, reason='Private reason', plan='Private plan')
        cls.maintenance = TechnicalMaintenanceRequest.objects.create(maintenance_type='DATABASE', environment='DEVELOPMENT', priority='MEDIUM', access_requirement='READ', description='Private details', safeguards='Private plan', requested_by=cls.dev)

    def issue_event(self):
        return TechnicalIssueHistory.objects.create(issue=self.issue, actor=self.admin, action='ASSIGN', previous_status='OPEN', new_status='OPEN', reason='Private reason')

    def change_event(self):
        return CodeChangeHistory.objects.create(change=self.change, actor=self.dev, action='SUBMIT', revision=1, reason='Private reason')

    def release_event(self):
        return ReleaseHistory.objects.create(release=self.release, actor=self.dev, action='PREPARE', reason='Private reason')

    def rollback_event(self):
        return RollbackHistory.objects.create(rollback=self.rollback, actor=self.admin, action='APPROVE', notes='Private notes')

    def maintenance_event(self):
        return TechnicalMaintenanceHistory.objects.create(maintenance=self.maintenance, actor=self.admin, action='APPROVE', reason='Private reason')

    def assert_recipients(self, source, history, *assignments):
        notices = PlatformEventNotice.objects.filter(source=source, history_id=history.pk)
        self.assertEqual(set(notices.values_list('assignment_id', flat=True)), {a.pk for a in assignments})
        self.assertEqual(notices.count(), len(assignments))

    def test_issue_fanout(self):
        self.assert_recipients('TECHNICAL_ISSUE', self.issue_event(), self.peer_role, self.dev_role)

    def test_code_change_fanout(self):
        self.assert_recipients('CODE_CHANGE', self.change_event(), self.admin_role, self.peer_role, self.reviewer_role)

    def test_release_fanout(self):
        self.assert_recipients('RELEASE', self.release_event(), self.admin_role, self.peer_role)

    def test_rollback_fanout(self):
        self.assert_recipients('ROLLBACK', self.rollback_event(), self.peer_role, self.dev_role)

    def test_maintenance_fanout(self):
        self.assert_recipients('TECHNICAL_MAINTENANCE', self.maintenance_event(), self.peer_role, self.dev_role)

    def test_history_update_does_not_duplicate_receipts(self):
        event = self.release_event()
        event.reason = 'Updated private reason'
        event.save(update_fields=['reason'])
        self.assert_recipients('RELEASE', event, self.admin_role, self.peer_role)

    def test_reactivation_cutoff_excludes_old_assignment(self):
        PlatformRoleHistory.objects.create(assignment=self.dev_role, actor=self.admin, action='REACTIVATE', previous_active=False, new_active=True, reason='Fixture only')
        self.assert_recipients('TECHNICAL_ISSUE', self.issue_event(), self.peer_role)

    def test_inactive_user_excluded(self):
        self.dev.is_active = False
        self.dev.save(update_fields=['is_active'])
        self.assert_recipients('TECHNICAL_MAINTENANCE', self.maintenance_event(), self.peer_role)

    def test_rollback_transaction_removes_receipts(self):
        with transaction.atomic():
            event = self.rollback_event()
            self.assert_recipients('ROLLBACK', event, self.peer_role, self.dev_role)
            transaction.set_rollback(True)
        self.assertFalse(PlatformEventNotice.objects.filter(source='ROLLBACK').exists())

    def test_inbox_does_not_disclose_private_history(self):
        self.issue_event()
        self.maintenance_event()
        self.client.force_login(self.dev)
        response = self.client.get('/api/platform/developer/notifications/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['unread_count'], 2)
        self.assertNotIn('Private', str(data))
        self.assertEqual({n['source'] for n in data['notifications']}, {'TECHNICAL_ISSUE', 'TECHNICAL_MAINTENANCE'})
