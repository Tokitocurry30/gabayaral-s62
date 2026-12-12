from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import ConfigurationProposal, SecurityIncident, MaintenanceAnnouncement, BackupRecord, RecoveryRecord


class DashboardCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(email='admin@s5b10h.example.invalid', password='Test-only!1234')
        cls.dev = User.objects.create_user(email='dev@s5b10h.example.invalid', password='Test-only!1234')
        PlatformRoleAssignment.objects.create(user=cls.admin, role='PLATFORM_ADMIN', is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.dev, role='PLATFORM_DEVELOPER', is_active=True)

    def dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get('/api/platform/admin/dashboard/')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_empty_counts(self):
        data = self.dashboard()
        self.assertEqual(data['governance']['open_security_incidents'], 0)
        self.assertEqual(data['governance']['active_access_grants'], 0)
        self.assertIsNone(data['operations']['backup_details']['latest_observation'])
        self.assertIsNone(data['governance']['security_alerts'])

    def test_pending_reviews(self):
        before = self.dashboard()['summary']['pending_actions']
        ConfigurationProposal.objects.create(area='SECURITY', proposed_change='Test proposal', reason='Test', requested_by=self.admin)
        SecurityIncident.objects.create(title='Test incident', component='API', severity='HIGH', description='Test', reported_by=self.admin, assigned_to=self.dev, status='FINDINGS_SUBMITTED')
        RecoveryRecord.objects.create(concern='Test recovery', environment='DEVELOPMENT', priority='HIGH', created_by=self.admin, assigned_to=self.dev, status='PLAN_SUBMITTED')
        data = self.dashboard()
        self.assertEqual(data['summary']['pending_actions'], before + 3)
        self.assertEqual(data['governance']['open_security_incidents'], 1)
        self.assertEqual(data['operations']['recovery_details']['awaiting_review'], 1)

    def test_backup_observation_not_live_health(self):
        BackupRecord.objects.create(reference='TEST-H', environment='DEVELOPMENT', outcome='SUCCESS', observed_at=timezone.now(), evidence_reference='test', recorded_by=self.admin)
        data = self.dashboard()
        self.assertEqual(data['operations']['backup_details']['latest_observation']['outcome'], 'SUCCESS')
        self.assertEqual(data['operations']['backup_details']['live_status'], 'UNKNOWN')
        self.assertEqual(data['governance']['audit_by_source']['BACKUP_OBSERVATION'], 1)

    def test_maintenance_visibility(self):
        for status in ('DRAFT', 'PUBLISHED', 'RETIRED'):
            MaintenanceAnnouncement.objects.create(title=status, message='Test', category='MAINTENANCE_NOTICE', audience='PLATFORM_ADMINISTRATORS', status=status, created_by=self.admin, published_at=timezone.now())
        data = self.dashboard()
        self.assertEqual(data['operations']['maintenance'], 1)
        self.assertEqual(data['account']['unread_notifications'], 1)

    def test_developer_denied(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get('/api/platform/admin/dashboard/').status_code, 403)
