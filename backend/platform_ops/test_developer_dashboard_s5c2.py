from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import TechnicalIssue, GovernanceRequest, PlatformRoleHistory


class DeveloperDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'), ('dev','PLATFORM_DEVELOPER'), ('other','PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5c2.example.invalid', password='TestPassword!123')
            assignment = PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
            setattr(cls, name, user)
            setattr(cls, name + '_assignment', assignment)
        cls.url = '/api/platform/developer/dashboard/'

    def dashboard(self):
        self.client.force_login(self.dev)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_empty_counts(self):
        data = self.dashboard()
        self.assertEqual(data['summary'], {'assigned_issues':0,'in_progress':0,'release_candidates':0,'access_requests':0})
        self.assertEqual(data['work_queue'], [])
        self.assertIn('permissions', data)
        self.assertIn('system_status', data)

    def test_assignment_scope(self):
        mine = TechnicalIssue.objects.create(reported_by=self.admin, assigned_to=self.dev, title='Mine', description='Test', status='IN_PROGRESS')
        TechnicalIssue.objects.create(reported_by=self.dev, assigned_to=self.other, title='Other', description='Test')
        TechnicalIssue.objects.create(reported_by=self.dev, title='Unassigned', description='Test')
        data = self.dashboard()
        self.assertEqual(data['summary']['assigned_issues'], 1)
        self.assertEqual(data['summary']['in_progress'], 1)
        self.assertEqual([i['id'] for i in data['work_queue']], [mine.pk])

    def test_requests_are_personal(self):
        for user, status in [(self.dev,'PENDING'),(self.dev,'REJECTED'),(self.other,'PENDING')]:
            GovernanceRequest.objects.create(requested_by=user, request_type='DEVELOPER_ACCESS', status=status, title='Test', reason='Test')
        self.assertEqual(self.dashboard()['summary']['access_requests'], 1)

    def test_stale_assignment_after_reactivation(self):
        TechnicalIssue.objects.create(reported_by=self.admin, assigned_to=self.dev, assigned_at=timezone.now(), title='Old', description='Test')
        PlatformRoleHistory.objects.create(assignment=self.dev_assignment, actor=self.admin, action='REACTIVATE', new_active=True, reason='Test')
        self.assertEqual(self.dashboard()['summary']['assigned_issues'], 0)

    def test_role_restrictions(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.dev_assignment.is_active=False
        self.dev_assignment.save(update_fields=['is_active'])
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.url).status_code, 403)
