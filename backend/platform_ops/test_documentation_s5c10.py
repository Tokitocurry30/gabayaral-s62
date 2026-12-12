from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import TechnicalDocumentRevision, TechnicalDocumentHistory

class DocumentationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name,role in [('admin','PLATFORM_ADMIN'),('owner','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            u=get_user_model().objects.create_user(email=f'{name}@s5c10.example.invalid',password='TestPassword!123')
            PlatformRoleAssignment.objects.create(user=u,role=role,is_active=True)
            setattr(cls,name,u)
    def post(self,user,path,data):
        self.client.force_login(user)
        return self.client.post('/api/platform/'+path,data,content_type='application/json')
    def fields(self):
        return {'reference':'DOC-1','title':'API notes','category':'API','technical_summary':'Endpoint behavior.'}
    def create_doc(self):
        r=self.post(self.owner,'developer/documentation/',self.fields())
        self.assertEqual(r.status_code,201,r.content)
        return r.json()['document']['id']
    def test_publication_and_revision(self):
        pk=self.create_doc()
        self.assertEqual(self.post(self.owner,f'developer/documentation/{pk}/submit/',{'version':1}).status_code,200)
        self.assertEqual(self.post(self.admin,f'admin/documentation/{pk}/review/',{'version':1,'decision':'PUBLISH','reason':'Reviewed'}).status_code,200)
        data={**self.fields(),'version':1,'title':'Updated notes'}
        self.assertEqual(self.post(self.owner,f'developer/documentation/{pk}/revise/',data).status_code,200)
        self.assertEqual(TechnicalDocumentRevision.objects.get(document_id=pk,version=1).title,'API notes')
        self.assertEqual(TechnicalDocumentHistory.objects.filter(revision__document_id=pk).count(),4)
    def test_isolation(self):
        pk=self.create_doc(); self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/api/platform/developer/documentation/{pk}/').status_code,404)
    def test_stale_version(self):
        pk=self.create_doc()
        self.assertEqual(self.post(self.owner,f'developer/documentation/{pk}/submit/',{'version':2}).status_code,409)
    def test_self_review(self):
        pk=self.create_doc()
        self.post(self.owner,f'developer/documentation/{pk}/submit/',{'version':1})
        PlatformRoleAssignment.objects.create(user=self.owner,role='PLATFORM_ADMIN',is_active=True)
        self.assertEqual(self.post(self.owner,f'admin/documentation/{pk}/review/',{'version':1,'decision':'PUBLISH','reason':'Self'}).status_code,403)
    def test_invalid_link(self):
        self.assertEqual(self.post(self.owner,'developer/documentation/',{**self.fields(),'related_record_type':'RELEASE','related_record_id':999999}).status_code,400)
    def test_duplicate_reference(self):
        self.create_doc()
        self.assertEqual(self.post(self.owner,'developer/documentation/',self.fields()).status_code,409)
