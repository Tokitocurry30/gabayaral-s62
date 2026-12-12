import csv
import io
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import PlatformRoleHistory, BackupRecord


class AuditCompletionTests(TestCase):
    url = '/api/platform/admin/audit-events/'

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(email='audit-admin@s5b10d.example.invalid', password='Fixture-only!93zQ7m', is_active=True)
        cls.dev = User.objects.create_user(email='audit-dev@s5b10d.example.invalid', password='Fixture-only!93zQ7m', is_active=True)
        PlatformRoleAssignment.objects.create(user=cls.admin, role='PLATFORM_ADMIN', is_active=True)
        assignment = PlatformRoleAssignment.objects.create(user=cls.dev, role='PLATFORM_DEVELOPER', is_active=True)
        cls.event = PlatformRoleHistory.objects.create(assignment=assignment, actor=cls.admin, action='APPOINT', previous_active=False, new_active=True, reason='confidential reason')
        cls.backup = BackupRecord.objects.create(reference='s5b10d-observation', environment='TESTING', outcome='FAILED', observed_at=timezone.now(), evidence_reference='confidential evidence', recorded_by=cls.admin)

    def test_sources_and_detail(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['total'], 2)
        self.assertEqual({r['source'] for r in response.json()['events']}, {'ROLE_AUTHORIZATION', 'BACKUP_OBSERVATION'})
        detail = self.client.get(self.url + f'ROLE_AUTHORIZATION-{self.event.pk}/').json()['event']
        self.assertEqual(detail['new_status'], 'ACTIVE')
        self.assertNotContains(response, 'confidential')

    def test_filters(self):
        self.client.force_login(self.admin)
        params = {'source': 'ROLE_AUTHORIZATION', 'actor_id': self.admin.pk, 'action': 'APPOINT', 'start_date': '2000-01-01', 'end_date': '2099-12-31'}
        self.assertEqual(self.client.get(self.url, params).json()['total'], 1)
        self.assertEqual(self.client.get(self.url, {'actor_id': self.dev.pk}).json()['total'], 0)
        for params in ({'start_date': 'not-a-date'}, {'start_date': '2027-01-01', 'end_date': '2026-01-01'}, {'actor_id': '-1'}):
            self.assertEqual(self.client.get(self.url, params).status_code, 400)

    def test_csv_export(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url + 'export/', {'source': 'ROLE_AUTHORIZATION'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertIn('no-store', response['Cache-Control'])
        rows = list(csv.DictReader(io.StringIO(response.content.decode('utf-8'))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['id'], f'ROLE_AUTHORIZATION-{self.event.pk}')
        self.assertNotContains(response, 'confidential')

    def test_export_limit(self):
        self.client.force_login(self.admin)
        with patch('platform_ops.audit_views.EXPORT_LIMIT', 1):
            self.assertEqual(self.client.get(self.url + 'export/').status_code, 400)

    def test_export_authorization(self):
        self.assertEqual(self.client.get(self.url + 'export/').status_code, 401)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.url + 'export/').status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(self.url + 'export/').status_code, 405)
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.client.get(self.url + 'export/').status_code, 403)

    def test_csv_formula_neutralization(self):
        from .audit_views import csv_cell
        for value in ('=1+1', '+1', '-1', '@SUM(A1)', '\tfoo', '  =1'):
            self.assertTrue(csv_cell(value).startswith("'"))
        self.assertEqual(csv_cell('APPROVE'), 'APPROVE')
