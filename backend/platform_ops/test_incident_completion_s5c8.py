from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import SecurityIncident, IncidentHistory

class IncidentCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5c8.example.invalid', password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
            setattr(cls,name,user)
        cls.case = SecurityIncident.objects.create(title='Test case', component='API', severity='HIGH', description='Private administrative context', reported_by=cls.admin, assigned_to=cls.dev, status='ASSIGNED')
    def call(self,user,role,action='',data=None):
        self.client.force_login(user)
        path = f'/api/platform/{role}/{self.case.pk}/' + (action+'/' if action else '')
        return self.client.get(path) if data is None else self.client.post(path,data,content_type='application/json')
    def findings(self):
        return self.call(self.dev,'developer/vulnerabilities','investigate',{'findings':'Observed issue','risk':'HIGH','recommended_correction':'Review control'})
    def authorize(self):
        return self.call(self.admin,'admin/incidents','authorize',{'reason':'Reviewed','scope':'Test control'})
    def test_detail_isolation(self):
        self.assertEqual(self.call(self.other,'developer/vulnerabilities').status_code,404)
        r=self.call(self.dev,'developer/vulnerabilities')
        self.assertEqual(r.status_code,200)
        self.assertNotIn('description',r.json()['incident'])
    def test_reassign_invalidates_authorization(self):
        self.assertEqual(self.findings().status_code,200)
        self.assertEqual(self.authorize().status_code,200)
        self.assertEqual(self.call(self.admin,'admin/incidents','reassign',{'developer_id':self.other.pk,'reason':'Reassign investigation'}).status_code,200)
        self.case.refresh_from_db()
        self.assertEqual(self.case.status,'ASSIGNED')
        self.assertIsNone(self.case.authorized_by_id)
        self.assertEqual(self.case.findings,'')
        self.assertEqual(self.call(self.dev,'developer/vulnerabilities').status_code,404)
        self.assertEqual(self.call(self.other,'developer/vulnerabilities','validate',{'validation':'Test','passed':True}).status_code,409)
        self.assertTrue(IncidentHistory.objects.filter(incident=self.case,action='INVESTIGATE').exists())
    def test_history_visibility(self):
        self.findings(); self.authorize()
        admin=self.call(self.admin,'admin/incidents','history').json()['history']
        dev=self.call(self.dev,'developer/vulnerabilities').json()['history']
        self.assertEqual(len(admin),2)
        self.assertEqual(len(dev),1)
        self.assertNotIn('reason',dev[0])
        self.assertNotIn('actor_id',dev[0])
    def test_revoked_approver_blocks_validation(self):
        self.findings(); self.authorize()
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.call(self.dev,'developer/vulnerabilities','validate',{'validation':'Test','passed':True}).status_code,403)
    def test_reinvestigation_clears_old_findings(self):
        self.findings(); self.authorize()
        self.assertEqual(self.call(self.admin,'admin/incidents','reinvestigate',{'reason':'Recheck'}).status_code,200)
        self.case.refresh_from_db()
        self.assertEqual(self.case.findings,'')
        self.assertIsNone(self.case.authorized_by_id)
