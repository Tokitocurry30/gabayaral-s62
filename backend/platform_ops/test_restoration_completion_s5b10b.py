from django.test import TestCase
from django.contrib.auth import get_user_model
from accounts.models import PlatformRoleAssignment
from schools.models import School, SchoolMembership, SchoolRoleAssignment
from .models import GovernanceRequest


class RestorationCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin, cls.reviewer, cls.school_admin = [User.objects.create_user(email=f's5b10b-{i}@example.com', password='test-password-123', is_active=True) for i in range(3)]
        for user in (cls.admin, cls.reviewer):
            PlatformRoleAssignment.objects.create(user=user, role='PLATFORM_ADMIN', is_active=True)
        cls.school = School.objects.create(name='Restore test', code='S5B10B', is_active=False)
        cls.member = SchoolMembership.objects.create(school=cls.school,user=cls.school_admin,status='ACTIVE')
        cls.role = SchoolRoleAssignment.objects.create(membership=cls.member,role='SCHOOL_ADMIN',is_active=True)
        cls.prior = GovernanceRequest.objects.create(school=cls.school,requester_membership=cls.member,requested_by=cls.school_admin,request_type='WORKSPACE_DEACTIVATION',status='EXECUTED',execution_result='SUCCESS',title='Deactivate',reason='Test')
    base='/api/platform/admin/restoration-requests/'
    def post(self,url,data):
        return self.client.post(url,data,content_type='application/json')
    def create(self):
        self.client.force_login(self.admin)
        r=self.post(self.base,{'school_id':self.school.pk,'reason':'Restore test'})
        self.assertEqual(r.status_code,201,r.content)
        return self.base+str(r.json()['id'])+'/'
    def review_data(self,url):
        snap=self.client.get(url).json()['revalidation']
        return {'decision':'APPROVE','reason':'Reviewed','fingerprint':snap['fingerprint'],'reviewed_ids':snap['ids'],'eligibility_confirmed':True,'retention_integrity_confirmed':True,'holds_cleared':True}
    def approve(self,url):
        self.client.force_login(self.reviewer)
        r=self.post(url+'review/',self.review_data(url))
        self.assertEqual(r.status_code,200,r.content)
    def execute(self,url):
        return self.post(url+'execute/',{'reason':'Authorized restoration','confirm_restoration':True})
    def test_full_workflow(self):
        url=self.create(); self.approve(url)
        self.assertEqual(self.execute(url).status_code,200)
        self.school.refresh_from_db(); self.assertTrue(self.school.is_active)
        self.assertEqual(self.execute(url).status_code,409)
    def test_self_review_denied(self):
        url=self.create(); self.assertEqual(self.post(url+'review/',self.review_data(url)).status_code,403)
    def test_stale_review_blocks_execution(self):
        url=self.create(); self.approve(url)
        self.role.is_active=False; self.role.save(update_fields=['is_active'])
        self.assertEqual(self.execute(url).status_code,409)
        self.school.refresh_from_db(); self.assertFalse(self.school.is_active)
    def test_duplicate_intake(self):
        self.create(); self.assertEqual(self.post(self.base,{'school_id':self.school.pk,'reason':'Duplicate'}).status_code,409)
    def test_missing_attestation(self):
        url=self.create(); self.client.force_login(self.reviewer)
        data=self.review_data(url); data['holds_cleared']=False
        self.assertEqual(self.post(url+'review/',data).status_code,400)
    def test_cancel(self):
        url=self.create(); self.assertEqual(self.post(url+'cancel/',{'reason':'Withdraw'}).status_code,200)
        self.create()
    def test_invalid_active_role_blocks_review(self):
        url=self.create(); self.client.force_login(self.reviewer)
        self.member.status='SUSPENDED'; self.member.save(update_fields=['status'])
        self.assertEqual(self.post(url+'review/',self.review_data(url)).status_code,409)
