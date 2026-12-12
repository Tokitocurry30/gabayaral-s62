from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import CodeChange


class QualityAssuranceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name,role in [('admin','PLATFORM_ADMIN'),('owner','PLATFORM_DEVELOPER'),('reviewer','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user=get_user_model().objects.create_user(email=f'{name}@s5c3.example.invalid',password='TestPassword!123')
            PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)
        cls.change=CodeChange.objects.create(reference='QA-1',description='Test change',component='API',owner=cls.owner)

    def action(self,user,action,data=None,prefix='developer'):
        self.client.force_login(user)
        return self.client.post(f'/api/platform/{prefix}/code-changes/{self.change.pk}/{action}/',data or {},content_type='application/json')

    def accept(self):
        self.assertEqual(self.action(self.owner,'submit').status_code,200)
        self.assertEqual(self.action(self.admin,'assign',{'reviewer_id':self.reviewer.pk},'admin').status_code,200)
        self.assertEqual(self.action(self.reviewer,'review',{'decision':'ACCEPT','reason':'Reviewed'}).status_code,200)

    def test_isolation(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/api/platform/developer/code-changes/{self.change.pk}/').status_code,404)

    def test_self_review(self):
        self.action(self.owner,'submit')
        self.assertEqual(self.action(self.owner,'review',{'decision':'ACCEPT','reason':'Self'}).status_code,403)
        self.assertEqual(self.action(self.admin,'assign',{'reviewer_id':self.owner.pk},'admin').status_code,400)

    def test_test_before_review(self):
        self.assertEqual(self.action(self.owner,'tests',{'test_type':'FUNCTIONAL','result':'PASSED','environment':'TESTING','findings':'Manual'}).status_code,409)

    def test_readiness_and_revision(self):
        self.accept()
        for kind in ['FUNCTIONAL','INTEGRATION','SECURITY','COMPATIBILITY']:
            response=self.action(self.owner,'tests',{'test_type':kind,'result':'PASSED','environment':'TESTING','findings':'Manual report'})
            self.assertEqual(response.status_code,201)
        self.assertTrue(response.json()['code_change']['qa_ready'])
        response=self.action(self.owner,'tests',{'test_type':'SECURITY','result':'FAILED','environment':'TESTING','findings':'New failure'})
        self.assertFalse(response.json()['code_change']['qa_ready'])
        response=self.action(self.owner,'revise',{'description':'Corrected change'})
        self.assertEqual(response.json()['code_change']['revision'],2)
        self.assertFalse(response.json()['code_change']['qa_ready'])

    def test_revoked_reviewer(self):
        self.action(self.owner,'submit')
        self.action(self.admin,'assign',{'reviewer_id':self.reviewer.pk},'admin')
        PlatformRoleAssignment.objects.filter(user=self.reviewer).update(is_active=False)
        self.assertEqual(self.action(self.reviewer,'review',{'decision':'ACCEPT','reason':'Denied'}).status_code,403)
