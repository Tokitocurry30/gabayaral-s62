from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, DeveloperAccessGrant, PlatformRoleHistory
from .access_service import has_scoped_access


class LifecycleFreshnessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user(email='admin@s5r5e2.example.invalid', password='TestPassword!123')
        cls.dev = get_user_model().objects.create_user(email='dev@s5r5e2.example.invalid', password='TestPassword!123')
        PlatformRoleAssignment.objects.create(user=cls.admin, role='PLATFORM_ADMIN', is_active=True)
        cls.assignment = PlatformRoleAssignment.objects.create(user=cls.dev, role='PLATFORM_DEVELOPER', is_active=True)

    def request_record(self):
        return GovernanceRequest.objects.create(request_type='DEVELOPER_ACCESS', requested_by=self.dev, title='Audit', reason='Test', scope='Summary', resource='PLATFORM_AUDIT_SUMMARY', environment='TESTING', requested_permissions=['READ'], requested_duration_minutes=60, priority='HIGH')

    def reactivate_history(self):
        # Deliberately simulate a surviving legacy record after fresh authorization.
        PlatformRoleHistory.objects.create(assignment=self.assignment, actor=self.admin, action='REACTIVATE', previous_active=False, new_active=True, reason='Test lifecycle boundary')

    def approve(self, record):
        self.client.force_login(self.admin)
        return self.client.post(f'/api/platform/admin/requests/{record.pk}/review/', {'decision':'APPROVE','reason':'Test','approved_permissions':['READ'],'expires_at':(timezone.now()+timedelta(minutes=30)).isoformat()}, content_type='application/json')

    def allowed(self):
        return has_scoped_access(self.dev, resource='PLATFORM_AUDIT_SUMMARY', environment='TESTING', permission='READ')

    def test_stale_pending_request_denied(self):
        record=self.request_record()
        self.reactivate_history()
        self.assertEqual(self.approve(record).status_code,409)
        record.refresh_from_db()
        self.assertEqual(record.status,'PENDING')
        self.assertFalse(DeveloperAccessGrant.objects.filter(request=record).exists())

    def test_surviving_old_grant_denied(self):
        record=self.request_record()
        self.assertEqual(self.approve(record).status_code,200)
        self.assertTrue(self.allowed())
        self.reactivate_history()
        self.assertFalse(self.allowed())
        self.assertTrue(DeveloperAccessGrant.objects.filter(request=record,revoked_at__isnull=True).exists())

    def test_fresh_request_allowed(self):
        self.reactivate_history()
        self.assertEqual(self.approve(self.request_record()).status_code,200)
        self.assertTrue(self.allowed())

    def test_historical_request_read_preserved(self):
        record=self.request_record()
        self.reactivate_history()
        self.client.force_login(self.dev)
        response=self.client.get('/api/platform/developer/requests/')
        self.assertEqual(response.status_code,200)
        self.assertIn(record.pk,[r['id'] for r in response.json()['requests']])
