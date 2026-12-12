from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, DeveloperAccessGrant
from .access_service import has_scoped_access

class AccessGrantTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(email='s5b4-admin@example.com', password='test-password-123', is_active=True)
        cls.dev = User.objects.create_user(email='s5b4-dev@example.com', password='test-password-123', is_active=True)
        cls.other = User.objects.create_user(email='s5b4-other@example.com', password='test-password-123', is_active=True)
        for user, role in [(cls.admin,'PLATFORM_ADMIN'),(cls.dev,'PLATFORM_DEVELOPER'),(cls.other,'PLATFORM_DEVELOPER')]:
            PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
        cls.record = GovernanceRequest.objects.create(request_type='DEVELOPER_ACCESS', requested_by=cls.dev, title='Read logs', reason='Test', scope='Logs', resource='API_LOGS', environment='TESTING', requested_permissions=['READ'], requested_duration_minutes=60, priority='HIGH')

    def approve(self, **changes):
        self.client.force_login(self.admin)
        data = dict(decision='APPROVE', reason='Test', approved_permissions=['READ'], expires_at=(timezone.now()+timedelta(minutes=30)).isoformat())
        data.update(changes)
        return self.client.post(f'/api/platform/admin/requests/{self.record.pk}/review/', data, content_type='application/json')

    def allowed(self, user=None, **changes):
        scope = dict(resource='API_LOGS', environment='TESTING', permission='READ')
        scope.update(changes)
        return has_scoped_access(user or self.dev, **scope)

    def test_approval_scope(self):
        self.assertEqual(self.approve().status_code, 200)
        self.assertTrue(self.allowed())
        self.assertFalse(self.allowed(environment='PRODUCTION'))
        self.assertFalse(self.allowed(resource='ACADEMIC_RECORDS'))
        self.assertFalse(self.allowed(permission='WRITE'))
        self.assertFalse(self.allowed(self.other))

    def test_excess_duration(self):
        self.assertEqual(self.approve(expires_at=(timezone.now()+timedelta(hours=2)).isoformat()).status_code, 400)
        self.assertFalse(self.allowed())

    def test_expired(self):
        self.assertEqual(self.approve().status_code, 200)
        past = timezone.now()-timedelta(seconds=1)
        DeveloperAccessGrant.objects.update(expires_at=past)
        GovernanceRequest.objects.filter(pk=self.record.pk).update(expires_at=past)
        self.assertFalse(self.allowed())

    def test_revocation(self):
        self.assertEqual(self.approve().status_code, 200)
        grant = DeveloperAccessGrant.objects.get(request=self.record)
        url = f'/api/platform/admin/access-grants/{grant.pk}/revoke/'
        self.assertEqual(self.client.post(url, {'reason':'No longer required'}, content_type='application/json').status_code, 200)
        self.assertFalse(self.allowed())
        self.assertEqual(self.client.post(url, {'reason':'Repeat'}, content_type='application/json').status_code, 409)
        self.assertTrue(self.record.history.filter(action='REVOKE_ACCESS').exists())

    def test_legacy_approval_no_grant(self):
        GovernanceRequest.objects.filter(pk=self.record.pk).update(status='APPROVED', reviewed_by=self.admin, expires_at=timezone.now()+timedelta(hours=1))
        self.assertFalse(self.allowed())

    def test_role_revoked(self):
        self.assertEqual(self.approve().status_code, 200)
        PlatformRoleAssignment.objects.filter(user=self.dev).update(is_active=False)
        self.assertFalse(self.allowed())

    def test_own_grants_only(self):
        self.assertEqual(self.approve().status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/api/platform/developer/access-grants/').json()['total'],0)
        self.assertEqual(self.client.get('/api/platform/admin/access-grants/').status_code,403)

    def test_request_creation(self):
        self.client.force_login(self.dev)
        data = dict(request_type='DEVELOPER_ACCESS', title='Read logs', reason='Test', scope='Logs', resource='API_LOGS', environment='TESTING', requested_permissions=['READ'], requested_duration_minutes=30, priority='HIGH')
        self.assertEqual(self.client.post('/api/platform/developer/requests/',data,content_type='application/json').status_code,201)
        data['requested_permissions']=['WRITE']
        self.assertEqual(self.client.post('/api/platform/developer/requests/',data,content_type='application/json').status_code,400)

    def test_self_approval(self):
        PlatformRoleAssignment.objects.create(user=self.dev,role='PLATFORM_ADMIN',is_active=True)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.post(f'/api/platform/admin/requests/{self.record.pk}/review/',dict(decision='APPROVE',reason='Test',approved_permissions=['READ'],expires_at=(timezone.now()+timedelta(minutes=30)).isoformat()),content_type='application/json').status_code,403)
