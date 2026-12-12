import csv
import io
from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import (CodeChange, CodeChangeHistory, ReleaseCandidate, ReleaseHistory,
                     GovernanceRequest, RollbackRecord, RollbackHistory,
                     TechnicalMaintenanceRequest, TechnicalMaintenanceHistory,
                     TechnicalDocument, TechnicalDocumentRevision, TechnicalDocumentHistory)


class TechnicalAuditTests(TestCase):
    url = '/api/platform/admin/audit-events/'

    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin', 'PLATFORM_ADMIN'), ('owner', 'PLATFORM_DEVELOPER'),
                           ('reviewer', 'PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5r5e1.example.invalid', password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
            setattr(cls, name, user)
        c = CodeChange.objects.create(reference='AUD-C', description='Private text', component='API', owner=cls.owner)
        ch = CodeChangeHistory.objects.create(change=c, actor=cls.owner, action='RECORD_TEST', revision=1, reason='Private text')
        r = ReleaseCandidate.objects.create(reference='AUD-R', version='audit-1', owner=cls.owner, change=c, change_revision=1, target_environment='TESTING', validation_environment='TESTING', reviewed_by=cls.reviewer, description='Private text', testing_summary='Test', deployment_plan='Plan', rollback_plan='Plan')
        rh = ReleaseHistory.objects.create(release=r, actor=cls.owner, action='PREPARE', reason='Private text')
        g = GovernanceRequest.objects.create(request_type='DEPLOYMENT', requested_by=cls.owner, release=r, title='Audit test', reason='Test')
        rb = RollbackRecord.objects.create(deployment=g, requested_by=cls.owner, reason='Test', plan='Test')
        rbh = RollbackHistory.objects.create(rollback=rb, actor=cls.owner, action='REQUEST', notes='Private text')
        m = TechnicalMaintenanceRequest.objects.create(maintenance_type='DATABASE', environment='TESTING', priority='LOW', access_requirement='Read', description='Test', safeguards='Test', requested_by=cls.owner)
        mh = TechnicalMaintenanceHistory.objects.create(maintenance=m, actor=cls.owner, action='REQUEST', reason='Private text')
        d = TechnicalDocument.objects.create(reference='AUD-D', owner=cls.owner)
        v = TechnicalDocumentRevision.objects.create(document=d, version=1, title='Test', category='API', technical_summary='Private text')
        dh = TechnicalDocumentHistory.objects.create(revision=v, actor=cls.owner, action='CREATE', reason='Private text')
        cls.expected = {'CODE_CHANGE': (ch.pk, c.pk), 'RELEASE': (rh.pk, r.pk),
                        'ROLLBACK': (rbh.pk, rb.pk), 'TECHNICAL_MAINTENANCE': (mh.pk, m.pk),
                        'TECHNICAL_DOCUMENT': (dh.pk, d.pk)}

    def test_list_and_detail(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['total'], 5)
        self.assertNotContains(response, 'Private text')
        for source, (pk, target) in self.expected.items():
            detail = self.client.get(f'{self.url}{source}-{pk}/')
            self.assertEqual(detail.status_code, 200)
            event = detail.json()['event']
            self.assertEqual(event['target_id'], target)
            self.assertEqual(event['actor_id'], self.owner.pk)
            self.assertIsNone(event['actor_role'])
            self.assertIsNone(event['previous_status'])
            self.assertIsNone(event['new_status'])
            self.assertNotContains(detail, 'Private text')

    def test_filters_and_csv(self):
        self.client.force_login(self.admin)
        for source, (pk, target) in self.expected.items():
            params = {'source': source, 'actor_id': self.owner.pk, 'target_id': target}
            self.assertEqual(self.client.get(self.url, params).json()['total'], 1)
            response = self.client.get(self.url + 'export/', params)
            self.assertEqual(response.status_code, 200)
            rows = list(csv.DictReader(io.StringIO(response.content.decode())))
            self.assertEqual([r['id'] for r in rows], [f'{source}-{pk}'])
            self.assertNotContains(response, 'Private text')
        self.assertEqual(self.client.get(self.url, {'action': 'RECORD_TEST'}).json()['total'], 1)

    def test_dashboard_counts_match(self):
        self.client.force_login(self.admin)
        response = self.client.get('/api/platform/admin/dashboard/')
        self.assertEqual(response.status_code, 200)
        governance = response.json()['governance']
        self.assertEqual(governance['audit_events'], self.client.get(self.url).json()['total'])
        for source in self.expected:
            self.assertEqual(governance['audit_by_source'][source], 1)

    def test_denial(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get(self.url + 'export/').status_code, 403)
        self.client.force_login(self.admin)
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.client.get(self.url).status_code, 403)
