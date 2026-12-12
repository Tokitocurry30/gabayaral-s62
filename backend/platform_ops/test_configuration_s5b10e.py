from django.contrib.auth import get_user_model
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import ConfigurationProposal, ConfigurationHistory


class ConfigurationTests(TestCase):
    url='/api/platform/admin/settings/proposals/'
    payload={'area':'SECURITY','proposed_change':'Review account policy','reason':'Test proposal'}

    @classmethod
    def setUpTestData(cls):
        for name,role in [('admin','PLATFORM_ADMIN'),('reviewer','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER')]:
            u=get_user_model().objects.create_user(email=f'{name}@s5b10e.example.invalid',password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=u,role=role,is_active=True)
            setattr(cls,name,u)

    def submit(self):
        self.client.force_login(self.admin)
        r=self.client.post(self.url,self.payload,content_type='application/json')
        self.assertEqual(r.status_code,201,r.content)
        return r.json()['proposal']['id']

    def test_review_and_history(self):
        pk=self.submit()
        url=f'{self.url}{pk}/review/'
        payload={'decision':'APPROVED','reason':'Reviewed'}
        self.assertEqual(self.client.post(url,payload,content_type='application/json').status_code,403)
        self.client.force_login(self.reviewer)
        r=self.client.post(url,payload,content_type='application/json')
        self.assertEqual(r.status_code,200,r.content)
        self.assertFalse(r.json()['proposal']['applied'])
        self.assertEqual(self.client.post(url,payload,content_type='application/json').status_code,409)
        self.assertEqual(ConfigurationHistory.objects.filter(proposal_id=pk).count(),2)
        self.assertEqual(self.client.get('/api/platform/admin/audit-events/?source=CONFIGURATION').json()['total'],2)

    def test_invalid_area(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(self.url,dict(self.payload,area='DEBUG'),content_type='application/json').status_code,400)
        self.assertFalse(ConfigurationProposal.objects.exists())

    def test_permissions(self):
        self.assertEqual(self.client.get(self.url).status_code,401)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertEqual(self.client.get('/api/platform/school/maintenance/').status_code,403)

    def test_runtime_settings_still_locked(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.patch('/api/platform/admin/settings/',{'DEBUG':True},content_type='application/json').status_code,405)
