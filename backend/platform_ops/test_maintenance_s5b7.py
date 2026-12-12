from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import MaintenanceAnnouncement, MaintenanceHistory


class MaintenanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5b7.example.invalid',password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)

    base = '/api/platform/admin/maintenance/'
    payload = {'title':'Test notice','message':'Test message','category':'SERVICE_INFORMATION','audience':'ALL_SCHOOL_WORKSPACES'}

    def create(self):
        self.client.force_login(self.admin)
        res = self.client.post(self.base,self.payload,content_type='application/json')
        self.assertEqual(res.status_code,201)
        return res.json()['announcement']['id']

    def action(self, pk, action, version):
        return self.client.post(f'{self.base}{pk}/{action}/',{'reason':'Test review','expected_version':version},content_type='application/json')

    def test_anonymous(self):
        self.assertEqual(self.client.get(self.base).status_code,401)

    def test_developer_denied(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.base).status_code,403)
        self.assertEqual(self.client.post(self.base,self.payload,content_type='application/json').status_code,403)

    def test_invalid_window(self):
        self.client.force_login(self.admin)
        data = dict(self.payload,category='MAINTENANCE_NOTICE',starts_at='2027-01-02T12:00:00+08:00',ends_at='2027-01-01T12:00:00+08:00')
        self.assertEqual(self.client.post(self.base,data,content_type='application/json').status_code,400)
        self.assertEqual(MaintenanceAnnouncement.objects.count(),0)

    def test_lifecycle_and_audit(self):
        pk = self.create()
        self.assertEqual(self.action(pk,'publish',1).status_code,200)
        self.assertEqual(self.action(pk,'publish',2).status_code,409)
        self.assertEqual(self.action(pk,'retire',2).status_code,200)
        self.assertEqual(MaintenanceAnnouncement.objects.get(pk=pk).status,'RETIRED')
        self.assertEqual(MaintenanceHistory.objects.filter(announcement_id=pk).count(),3)
        self.assertEqual(self.client.get('/api/platform/admin/audit-events/?source=MAINTENANCE').json()['total'],3)

    def test_update_and_stale_version(self):
        pk = self.create()
        url = f'{self.base}{pk}/'
        data = {'title':'Updated','reason':'Correction','expected_version':1}
        self.assertEqual(self.client.patch(url,data,content_type='application/json').status_code,200)
        self.assertEqual(self.client.patch(url,data,content_type='application/json').status_code,409)
        self.assertEqual(self.action(pk,'publish',2).status_code,200)
        data['expected_version'] = 3
        self.assertEqual(self.client.patch(url,data,content_type='application/json').status_code,409)

    def test_settings_fail_closed(self):
        self.client.force_login(self.admin)
        url = '/api/platform/admin/settings/'
        self.assertFalse(self.client.get(url).json()['updates_enabled'])
        self.assertEqual(self.client.patch(url,{'DEBUG':True},content_type='application/json').status_code,405)

    def test_revoked_admin(self):
        pk = self.create()
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.action(pk,'publish',1).status_code,403)

    def test_no_delete(self):
        pk = self.create()
        self.assertEqual(self.client.delete(f'{self.base}{pk}/').status_code,405)
