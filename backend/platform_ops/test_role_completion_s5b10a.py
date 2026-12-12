from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import PlatformRoleHistory


class RoleCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ('admin','target','dev'):
            u = get_user_model().objects.create_user(email=f'{name}@s5b10a.example.invalid', password='Original!1234', is_email_verified=True)
            setattr(cls,name,u)
        cls.admin_role = PlatformRoleAssignment.objects.create(user=cls.admin,role='PLATFORM_ADMIN',is_active=True)
        cls.dev_role = PlatformRoleAssignment.objects.create(user=cls.dev,role='PLATFORM_DEVELOPER',is_active=True)

    def post(self, suffix, data):
        return self.client.post('/api/platform/admin/role-authorizations/'+suffix,data,content_type='application/json')

    def test_appoint_and_revoke(self):
        self.client.force_login(self.admin)
        response = self.post('appoint-developer/',{'user_id':self.target.pk,'reason':'Authorized technical work'})
        self.assertEqual(response.status_code,201)
        pk = response.json()['assignment_id']
        self.assertEqual(self.post(f'{pk}/revoke/',{'reason':'Authorization ended'}).status_code,200)
        self.assertFalse(PlatformRoleAssignment.objects.get(pk=pk).is_active)
        self.assertEqual(PlatformRoleHistory.objects.filter(assignment_id=pk).count(),2)
        self.assertEqual(self.post('appoint-developer/',{'user_id':self.target.pk,'reason':'Reappoint'}).status_code,409)

    def test_no_admin_revocation(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.post(f'{self.admin_role.pk}/revoke/',{'reason':'Test'}).status_code,403)

    def test_developer_denied(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.post('appoint-developer/',{'user_id':self.target.pk,'reason':'Test'}).status_code,403)

    def test_no_role_injection(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.post('appoint-developer/',{'user_id':self.target.pk,'reason':'Test','role':'PLATFORM_ADMIN'}).status_code,400)
