from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, GovernanceHistory, TechnicalIssue, TechnicalIssueHistory


class PlatformAuditTests(TestCase):
    url = '/api/platform/admin/audit-events/'

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(email='s5b5-admin@example.com', password='test-password-123', is_active=True)
        cls.dev = User.objects.create_user(email='s5b5-dev@example.com', password='test-password-123', is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.admin, role='PLATFORM_ADMIN', is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.dev, role='PLATFORM_DEVELOPER', is_active=True)
        record = GovernanceRequest.objects.create(request_type='DEVELOPER_ACCESS', requested_by=cls.dev, title='Test', reason='private reason')
        cls.gov = GovernanceHistory.objects.create(governance_request=record, actor=cls.admin, actor_role='PLATFORM_ADMIN', action='APPROVE', previous_status='PENDING', new_status='APPROVED', reason='private reason')
        issue = TechnicalIssue.objects.create(reported_by=cls.dev, title='Test', description='private description')
        cls.tech = TechnicalIssueHistory.objects.create(issue=issue, actor=cls.dev, previous_status='', new_status='OPEN', reason='private reason')

    def test_anonymous(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_developer_denied(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get(self.url + f'GOVERNANCE-{self.gov.pk}/').status_code, 403)

    def test_merged_history(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['total'], 2)
        self.assertEqual({e['id'] for e in data['events']}, {f'GOVERNANCE-{self.gov.pk}', f'TECHNICAL_ISSUE-{self.tech.pk}'})
        self.assertNotContains(response, 'private reason')
        self.assertNotContains(response, 'private description')
        self.assertIsNone(next(e for e in data['events'] if e['source']=='TECHNICAL_ISSUE')['actor_role'])

    def test_filter_and_detail(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url, {'source':'GOVERNANCE'}).json()['total'], 1)
        self.assertEqual(self.client.get(self.url + f'GOVERNANCE-{self.gov.pk}/').json()['event']['action'], 'APPROVE')
        self.assertEqual(self.client.get(self.url + 'UNKNOWN-1/').status_code, 404)
        self.assertEqual(self.client.get(self.url, {'page':'0'}).status_code, 400)
        self.assertEqual(self.client.get(self.url, {'source':'UNKNOWN'}).status_code, 400)

    def test_read_only(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.assertEqual(self.client.delete(self.url + f'GOVERNANCE-{self.gov.pk}/').status_code, 405)
        self.assertEqual(GovernanceHistory.objects.count(), 1)

    def test_revoked_admin(self):
        self.client.force_login(self.admin)
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.client.get(self.url).status_code, 403)
