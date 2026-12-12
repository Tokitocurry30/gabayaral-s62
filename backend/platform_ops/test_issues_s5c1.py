from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import TechnicalIssue, TechnicalIssueHistory


class IssueAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            u=get_user_model().objects.create_user(email=f'{name}@s5c1.example.invalid',password='TestPassword!123')
            PlatformRoleAssignment.objects.create(user=u,role=role,is_active=True)
            setattr(cls,name,u)
        cls.issue=TechnicalIssue.objects.create(reported_by=cls.dev,title='API issue',description='Test',component='API')

    def post(self,path,data):
        return self.client.post('/api/platform/issues/'+path,data,content_type='application/json')

    def assign(self,user):
        self.client.force_login(self.admin)
        return self.post(f'{self.issue.pk}/assign/',{'developer_id':user.pk,'reason':'Triage complete'})

    def test_reporter_not_assigned(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get('/api/platform/issues/').json()['total_issues'],0)
        self.assertEqual(self.client.get(f'/api/platform/issues/{self.issue.pk}/').status_code,404)

    def test_assignment_and_reassignment(self):
        self.assertEqual(self.assign(self.dev).status_code,200)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get('/api/platform/issues/').json()['total_issues'],1)
        self.assertEqual(self.assign(self.other).status_code,200)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(f'/api/platform/issues/{self.issue.pk}/').status_code,404)
        self.assertEqual(TechnicalIssueHistory.objects.filter(issue=self.issue,action='ASSIGN').count(),2)

    def test_developer_cannot_assign(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.post(f'{self.issue.pk}/assign/',{'developer_id':self.dev.pk,'reason':'self'}).status_code,403)

    def test_investigation_and_close(self):
        self.assertEqual(self.assign(self.dev).status_code,200)
        self.client.force_login(self.dev)
        path=f'{self.issue.pk}/update/'
        self.assertEqual(self.post(path,{'status':'IN_PROGRESS','reason':'Investigating','findings':'Observed error'}).status_code,200)
        self.assertEqual(self.post(path,{'status':'BLOCKED','reason':'Awaiting evidence'}).status_code,200)
        self.assertEqual(self.post(path,{'status':'IN_PROGRESS','reason':'Evidence received'}).status_code,200)
        self.assertEqual(self.post(path,{'status':'RESOLVED','reason':'Correction validated'}).status_code,200)
        self.assertEqual(self.post(path,{'status':'CLOSED','reason':'Close'}).status_code,403)
        self.client.force_login(self.admin)
        self.assertEqual(self.post(path,{'status':'CLOSED','reason':'Reviewed'}).status_code,200)

    def test_revoked_role(self):
        self.assertEqual(self.assign(self.dev).status_code,200)
        PlatformRoleAssignment.objects.filter(user=self.dev).update(is_active=False)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get('/api/platform/issues/').status_code,403)

    def test_creation_and_filter(self):
        self.client.force_login(self.dev)
        result=self.post('',{'title':'New issue','description':'Test','component':'API','reproduction_steps':'Open page'})
        self.assertEqual(result.status_code,201)
        self.assertIsNone(result.json()['issue']['assigned_to_id'])
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get('/api/platform/issues/?search=New').json()['total_issues'],1)
        self.assertEqual(self.client.get('/api/platform/issues/?status=INVALID').status_code,400)
