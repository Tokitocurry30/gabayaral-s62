from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import SecurityIncident, IncidentHistory

class IncidentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user = User.objects.create_user(email=f'{name}@s5b6.example.invalid',password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)
        cls.case = SecurityIncident.objects.create(title='Test incident',component='API',severity='HIGH',description='Restricted administrative summary',reported_by=cls.admin,assigned_to=cls.dev,status='ASSIGNED')
    def post(self,user,path,data):
        self.client.force_login(user)
        return self.client.post('/api/platform/'+path,data,content_type='application/json')
    def admin_action(self,action,data):
        return self.post(self.admin,f'admin/incidents/{self.case.pk}/{action}/',data)
    def dev_action(self,action,data,user=None):
        return self.post(user or self.dev,f'developer/vulnerabilities/{self.case.pk}/{action}/',data)
    def test_anonymous(self):
        self.assertEqual(self.client.get('/api/platform/admin/incidents/').status_code,401)
    def test_admin_only(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get('/api/platform/admin/incidents/').status_code,403)
    def test_assignment_isolation(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/api/platform/developer/vulnerabilities/').json()['total'],0)
        self.assertEqual(self.dev_action('investigate',{},self.other).status_code,404)
    def test_no_admin_description_for_developer(self):
        self.client.force_login(self.dev)
        self.assertNotIn('description',self.client.get('/api/platform/developer/vulnerabilities/').json()['incidents'][0])
    def test_no_validation_before_approval(self):
        self.assertEqual(self.dev_action('validate',{'validation':'test','passed':True}).status_code,409)
    def test_full_workflow(self):
        self.assertEqual(self.dev_action('investigate',{'risk':'HIGH','findings':'Test findings','recommended_correction':'Test correction'}).status_code,200)
        self.assertEqual(self.admin_action('authorize',{'reason':'Reviewed','scope':'Test scope'}).status_code,200)
        self.assertEqual(self.dev_action('validate',{'validation':'Test result','passed':True}).status_code,200)
        self.assertEqual(self.admin_action('close',{'reason':'Reviewed result'}).status_code,200)
        self.case.refresh_from_db()
        self.assertEqual(self.case.status,'CLOSED')
        self.assertEqual(IncidentHistory.objects.filter(incident=self.case).count(),4)
        self.assertEqual(self.client.get('/api/platform/admin/audit-events/?source=SECURITY_INCIDENT').json()['total'],4)
    def test_failed_validation_cannot_close(self):
        self.dev_action('investigate',{'risk':'HIGH','findings':'Test','recommended_correction':'Test'})
        self.admin_action('authorize',{'reason':'Reviewed','scope':'Test'})
        self.dev_action('validate',{'validation':'Failed test','passed':False})
        self.assertEqual(self.admin_action('close',{'reason':'Test'}).status_code,409)
    def test_dual_role_self_authorization_denied(self):
        PlatformRoleAssignment.objects.create(user=self.dev,role='PLATFORM_ADMIN',is_active=True)
        self.dev_action('investigate',{'risk':'HIGH','findings':'Test','recommended_correction':'Test'})
        self.assertEqual(self.post(self.dev,f'admin/incidents/{self.case.pk}/authorize/',{'reason':'Test','scope':'Test'}).status_code,403)
    def test_revoked_developer(self):
        PlatformRoleAssignment.objects.filter(user=self.dev).update(is_active=False)
        self.assertEqual(self.dev_action('investigate',{}).status_code,403)
