from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import RecoveryRecord, RecoveryHistory


class RecoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user=get_user_model().objects.create_user(email=f'{name}@s5b8.example.invalid',password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)
        cls.case=RecoveryRecord.objects.create(concern='Test recovery',environment='TESTING',priority='HIGH',created_by=cls.admin,assigned_to=cls.dev)

    def call(self,user,path,data=None):
        self.client.force_login(user)
        url='/api/platform/'+path
        return self.client.get(url) if data is None else self.client.post(url,data,content_type='application/json')

    def plan(self,user=None):
        return self.call(user or self.dev,f'developer/recovery/{self.case.pk}/plan/',{'plan':'Review approved procedure','integrity_validation_plan':'Check data, service, access and documentation'})

    def review(self,user=None,decision='APPROVE'):
        return self.call(user or self.admin,f'admin/recovery/{self.case.pk}/review/',{'decision':decision,'reason':'Reviewed plan'})

    def test_anonymous(self):
        self.assertEqual(self.client.get('/api/platform/admin/recovery/').status_code,401)

    def test_admin_only(self):
        self.assertEqual(self.call(self.dev,'admin/backups/').status_code,403)

    def test_assignment_isolation(self):
        self.assertEqual(self.call(self.other,'developer/recovery/').json()['total'],0)
        self.assertEqual(self.plan(self.other).status_code,404)

    def test_unknown_provider(self):
        result=self.call(self.admin,'admin/backups/').json()
        self.assertEqual(result['provider_status'],'NOT_CONNECTED')
        self.assertEqual(result['live_backup_status'],'UNKNOWN')

    def test_manual_backup(self):
        body={'reference':'TEST-1','environment':'TESTING','outcome':'FAILED','observed_at':timezone.now().isoformat(),'evidence_reference':'Test ticket'}
        result=self.call(self.admin,'admin/backups/',body)
        self.assertEqual(result.status_code,201)
        self.assertEqual(result.json()['backup']['verification'],'ADMIN_REPORTED')
        self.assertEqual(self.call(self.admin,'admin/backups/',body).status_code,409)
        self.assertEqual(self.call(self.dev,'developer/backups/').json()['total'],0)

    def test_approval_and_blocked_execution(self):
        self.assertEqual(self.review().status_code,409)
        self.assertEqual(self.plan().status_code,200)
        self.assertEqual(self.review().status_code,200)
        self.assertEqual(self.call(self.dev,f'developer/recovery/{self.case.pk}/execute/',{}).status_code,409)
        self.case.refresh_from_db()
        self.assertEqual(self.case.status,'PLAN_APPROVED')
        self.assertEqual(RecoveryHistory.objects.filter(recovery=self.case).count(),2)
        self.assertEqual(self.call(self.admin,'admin/audit-events/?source=RECOVERY').json()['total'],2)

    def test_revision(self):
        self.assertEqual(self.plan().status_code,200)
        self.assertEqual(self.review(decision='RETURN').status_code,200)
        self.assertEqual(self.plan().status_code,200)

    def test_self_approval(self):
        PlatformRoleAssignment.objects.create(user=self.dev,role='PLATFORM_ADMIN',is_active=True)
        self.assertEqual(self.plan().status_code,200)
        self.assertEqual(self.review(self.dev).status_code,403)

    def test_revoked_developer(self):
        self.assertEqual(self.plan().status_code,200)
        PlatformRoleAssignment.objects.filter(user=self.dev).update(is_active=False)
        self.assertEqual(self.review().status_code,409)
        self.assertEqual(self.call(self.dev,'developer/recovery/').status_code,403)
