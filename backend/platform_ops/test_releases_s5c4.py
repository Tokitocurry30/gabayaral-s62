from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import CodeChange, ReleaseCandidate, QualityAssuranceRecord
from .qa_views import TYPES


class ReleaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name,role in [('admin','PLATFORM_ADMIN'),('owner','PLATFORM_DEVELOPER'),('reviewer','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            u=get_user_model().objects.create_user(email=f'{name}@s5c4.example.invalid',password='TestPassword!123')
            PlatformRoleAssignment.objects.create(user=u,role=role,is_active=True)
            setattr(cls,name,u)
        cls.change=CodeChange.objects.create(reference='QA-Release',description='Change',component='API',owner=cls.owner)

    def post(self,user,path,data):
        self.client.force_login(user)
        return self.client.post('/api/platform/'+path,data,content_type='application/json')

    def prepare_qa(self):
        path=f'developer/code-changes/{self.change.pk}/'
        self.assertEqual(self.post(self.owner,path+'submit/',{}).status_code,200)
        self.assertEqual(self.post(self.admin,f'admin/code-changes/{self.change.pk}/assign/',{'reviewer_id':self.reviewer.pk}).status_code,200)
        self.assertEqual(self.post(self.reviewer,path+'review/',{'decision':'ACCEPT','reason':'Reviewed'}).status_code,200)
        for kind in TYPES:
            self.assertEqual(self.post(self.owner,path+'tests/',{'test_type':kind,'result':'PASSED','environment':'STAGING','findings':'Manual report'}).status_code,201)

    def payload(self):
        return {'reference':'REL-1','version':'1.0.0','change_id':self.change.pk,'target_environment':'PRODUCTION','validation_environment':'STAGING','description':'Change','testing_summary':'Manual validation','deployment_plan':'Approved procedure required','rollback_plan':'Return to prior stable version'}

    def create(self):
        self.prepare_qa()
        r=self.post(self.owner,'developer/releases/',self.payload())
        self.assertEqual(r.status_code,201,r.content)
        return r.json()['release']

    def test_no_qa(self):
        self.assertEqual(self.post(self.owner,'developer/releases/',self.payload()).status_code,409)

    def test_prepare_and_dashboard(self):
        r=self.create()
        self.assertEqual(r['validation_state'],'VALIDATED')
        self.assertFalse(r['deployment_authorized'])
        self.assertEqual(len(r['qa_record_ids']),4)
        self.assertEqual(self.client.get('/api/platform/developer/dashboard/').json()['summary']['release_candidates'],1)
        self.assertEqual(self.post(self.owner,'developer/releases/',self.payload()).status_code,409)

    def test_scope(self):
        r=self.create()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/api/platform/developer/releases/{r['id']}/").status_code,404)
        self.assertEqual(self.client.get('/api/platform/developer/releases/').json()['total'],0)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/api/platform/admin/releases/{r['id']}/").status_code,200)

    def test_new_failed_qa_invalidates(self):
        r=self.create()
        QualityAssuranceRecord.objects.create(change=self.change,revision=1,actor=self.owner,test_type='SECURITY',environment='STAGING',result='FAILED',findings='Failure')
        self.assertEqual(self.client.get(f"/api/platform/developer/releases/{r['id']}/").json()['release']['validation_state'],'STALE')

    def test_withdraw(self):
        r=self.create()
        path=f"developer/releases/{r['id']}/withdraw/"
        self.assertEqual(self.post(self.owner,path,{'reason':'Correction required'}).status_code,200)
        self.assertEqual(self.post(self.owner,path,{'reason':'Again'}).status_code,409)
        self.assertEqual(ReleaseCandidate.objects.get(pk=r['id']).history.count(),2)

    def test_production_requires_staging(self):
        self.prepare_qa()
        data=self.payload(); data['validation_environment']='TESTING'
        self.assertEqual(self.post(self.owner,'developer/releases/',data).status_code,409)
