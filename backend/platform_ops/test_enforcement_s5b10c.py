from datetime import timedelta
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, DeveloperAccessGrant


@override_settings(GABAYARAL_ENVIRONMENT='TESTING')
class EnforcementTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(email='enforce-admin@example.com', password='test-password-123')
        self.dev = get_user_model().objects.create_user(email='enforce-dev@example.com', password='test-password-123')
        PlatformRoleAssignment.objects.create(user=self.admin, role='PLATFORM_ADMIN', is_active=True)
        self.assignment = PlatformRoleAssignment.objects.create(user=self.dev, role='PLATFORM_DEVELOPER', is_active=True)
        expiry = timezone.now()+timedelta(minutes=30)
        self.record = GovernanceRequest.objects.create(request_type='DEVELOPER_ACCESS', requested_by=self.dev, reviewed_by=self.admin, status='APPROVED', title='Audit summary', reason='Test', scope='Summary', resource='PLATFORM_AUDIT_SUMMARY', environment='TESTING', requested_permissions=['READ'], requested_duration_minutes=60, priority='HIGH', expires_at=expiry)
        self.grant = DeveloperAccessGrant.objects.create(request=self.record, approved_permissions=['READ'], expires_at=expiry)
        self.url = '/api/platform/developer/protected/audit-summary/'
        self.client.force_login(self.dev)

    def test_exact_scope(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertEqual(self.client.get(self.url).json()['environment'], 'TESTING')

    @override_settings(GABAYARAL_ENVIRONMENT='PRODUCTION')
    def test_wrong_environment(self):
        self.assertEqual(self.client.get(self.url+'?environment=TESTING').status_code, 403)

    @override_settings(GABAYARAL_ENVIRONMENT=None)
    def test_missing_environment(self):
        self.assertEqual(self.client.get(self.url).status_code, 503)

    def test_revoked_grant(self):
        self.grant.revoked_at = timezone.now()
        self.grant.save(update_fields=['revoked_at'])
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_revocation_cancels_requests(self):
        self.client.force_login(self.admin)
        response = self.client.post(f'/api/platform/admin/role-authorizations/{self.assignment.pk}/revoke/', {'reason':'Offboarding'}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.record.refresh_from_db()
        self.assertEqual(self.record.status, 'CANCELLED')
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.url).status_code, 403)
