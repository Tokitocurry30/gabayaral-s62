from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, DeveloperAccessGrant, TechnicalMaintenanceHistory


@override_settings(GABAYARAL_ENVIRONMENT='TESTING')
class DatabaseMaintenanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name,role in [('admin','PLATFORM_ADMIN'),('owner','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user=get_user_model().objects.create_user(email=f'{name}@s5c7.example.invalid',password='TestPassword!123')
            PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)

    def post(self,user,path,data):
        self.client.force_login(user)
        return self.client.post('/api/platform/'+path,data,content_type='application/json')

    def create_plan(self):
        response=self.post(self.owner,'developer/maintenance-requests/',{'maintenance_type':'MIGRATION','environment':'TESTING','priority':'HIGH','migration_reference':'platform_ops test migration','access_requirement':'Scoped access required','description':'Review migration readiness','safeguards':'Test database and backup required'})
        self.assertEqual(response.status_code,201,response.content)
        return response.json()['maintenance']['id']

    def test_plan_lifecycle(self):
        pk=self.create_plan()
        response=self.post(self.admin,f'admin/maintenance-requests/{pk}/review/',{'decision':'APPROVE','reason':'Reviewed safeguards'})
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()['maintenance']['approval_scope'],'PLAN_ONLY')
        self.assertFalse(response.json()['maintenance']['execution_available'])
        self.assertEqual(TechnicalMaintenanceHistory.objects.filter(maintenance_id=pk).count(),2)
        self.assertEqual(self.post(self.owner,f'developer/maintenance-requests/{pk}/cancel/',{'reason':'Withdraw plan'}).status_code,200)

    def test_isolation(self):
        pk=self.create_plan(); self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/api/platform/developer/maintenance-requests/{pk}/').status_code,404)

    def test_self_approval(self):
        pk=self.create_plan()
        PlatformRoleAssignment.objects.create(user=self.owner,role='PLATFORM_ADMIN',is_active=True)
        self.assertEqual(self.post(self.owner,f'admin/maintenance-requests/{pk}/review/',{'decision':'APPROVE','reason':'Self'}).status_code,403)

    def test_integration_observation(self):
        data={'reference':'INT-1','name':'Email','purpose':'Notification delivery'}
        self.assertEqual(self.post(self.owner,'developer/integrations/',data).status_code,403)
        response=self.post(self.admin,'admin/integrations/',data)
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(response.json()['integration']['status'],'UNKNOWN')
        self.assertEqual(response.json()['integration']['source'],'MANUAL_OBSERVATION')
        self.assertEqual(self.post(self.admin,'admin/integrations/',data).status_code,409)

    def test_migration_scope(self):
        self.client.force_login(self.owner)
        url='/api/platform/developer/migrations/'
        self.assertEqual(self.client.get(url).status_code,403)
        expiry=timezone.now()+timedelta(minutes=30)
        record=GovernanceRequest.objects.create(request_type='DEVELOPER_ACCESS',requested_by=self.owner,reviewed_by=self.admin,status='APPROVED',title='Migration status',reason='Test',scope='Status',resource='DATABASE_MIGRATION_STATUS',environment='TESTING',requested_permissions=['READ'],requested_duration_minutes=60,priority='HIGH',expires_at=expiry)
        grant=DeveloperAccessGrant.objects.create(request=record,approved_permissions=['READ'],expires_at=expiry)
        response=self.client.get(url)
        self.assertEqual(response.status_code,200,response.content)
        self.assertFalse(response.json()['execution_available'])
        self.assertEqual(response.json()['source'],'DJANGO_MIGRATION_RECORDER')
        grant.revoked_at=timezone.now(); grant.save(update_fields=['revoked_at'])
        self.assertEqual(self.client.get(url).status_code,403)

    def test_no_execution_route(self):
        pk=self.create_plan()
        self.assertEqual(self.post(self.owner,f'developer/maintenance-requests/{pk}/execute/',{}).status_code,404)
