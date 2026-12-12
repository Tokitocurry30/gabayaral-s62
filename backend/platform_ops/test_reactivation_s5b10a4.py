from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import PlatformRoleHistory

class ReactivationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ('senior','admin','dev'):
            setattr(cls,name,get_user_model().objects.create_user(email=f'{name}@s5b10a4.example.invalid',password='Original!1234',is_email_verified=True,registration_pending=False))
        PlatformRoleAssignment.objects.create(user=cls.senior,role='PLATFORM_ADMIN',is_active=True,is_senior=True)
        PlatformRoleAssignment.objects.create(user=cls.admin,role='PLATFORM_ADMIN',is_active=True)
        cls.record=PlatformRoleAssignment.objects.create(user=cls.dev,role='PLATFORM_DEVELOPER',is_active=False)
        cls.prior=PlatformRoleHistory.objects.create(assignment=cls.record,actor=cls.admin,action='REVOKE',previous_active=True,new_active=False,reason='Offboarding')
    def post(self, actor, **overrides):
        self.client.force_login(actor)
        data={'reason':'Approved fresh authorization','security_clearance':'Security review completed','scope_revalidated':True}
        data.update(overrides)
        return self.client.post(f'/api/platform/admin/role-authorizations/{self.record.pk}/reactivate/',data,content_type='application/json')
    def test_success_and_duplicate(self):
        self.assertEqual(self.post(self.senior).status_code,200)
        self.record.refresh_from_db()
        self.assertTrue(self.record.is_active)
        self.assertEqual(PlatformRoleHistory.objects.get(assignment=self.record,action='REACTIVATE').prior_revocation_id,self.prior.pk)
        self.assertEqual(self.post(self.senior).status_code,409)
    def test_regular_admin_denied(self):
        self.assertEqual(self.post(self.admin).status_code,403)
    def test_clearance_required(self):
        self.assertEqual(self.post(self.senior,security_clearance='').status_code,400)
    def test_scope_required(self):
        self.assertEqual(self.post(self.senior,scope_revalidated=False).status_code,400)
    def test_unverified_denied(self):
        self.dev.is_email_verified=False
        self.dev.save(update_fields=['is_email_verified'])
        self.assertEqual(self.post(self.senior).status_code,409)
