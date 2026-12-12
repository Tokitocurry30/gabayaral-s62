from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.db import transaction
from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, GovernanceHistory, PlatformEventNotice


class EventNoticeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5b10g.example.invalid', password='TestPassword!123')
            assignment = PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)
            setattr(cls,name+'_role',assignment)
        cls.record = GovernanceRequest.objects.create(request_type='DEVELOPER_ACCESS',requested_by=cls.dev,title='Confidential title',reason='Confidential reason')

    def event(self, actor, role, action):
        return GovernanceHistory.objects.create(governance_request=self.record,actor=actor,actor_role=role,action=action,previous_status='PENDING',new_status='APPROVED',reason='Confidential reason')

    def test_request_notifies_admin(self):
        self.event(self.dev,'PLATFORM_DEVELOPER','CREATE')
        self.client.force_login(self.admin)
        data=self.client.get('/api/platform/admin/notifications/').json()
        self.assertEqual(data['unread_count'],1)
        self.assertEqual(data['notifications'][0]['source'],'GOVERNANCE')
        self.assertNotIn('Confidential',str(data))

    def test_decision_isolation_and_read(self):
        self.event(self.admin,'PLATFORM_ADMIN','APPROVE')
        notice=PlatformEventNotice.objects.get(assignment=self.dev_role)
        url=f'/api/platform/developer/notifications/events/{notice.pk}/read/'
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url).status_code,404)
        self.client.force_login(self.dev)
        for _ in range(2):
            self.assertEqual(self.client.post(url).status_code,200)
        self.assertEqual(self.client.get('/api/platform/developer/notifications/unread-count/').json()['unread_count'],0)
        self.assertEqual(PlatformEventNotice.objects.count(),1)

    def test_mark_all(self):
        self.event(self.admin,'PLATFORM_ADMIN','APPROVE')
        self.client.force_login(self.dev)
        self.assertEqual(self.client.post('/api/platform/developer/notifications/read-all/').json()['unread_count'],0)

    def test_rollback(self):
        with transaction.atomic():
            self.event(self.admin,'PLATFORM_ADMIN','APPROVE')
            transaction.set_rollback(True)
        self.assertFalse(PlatformEventNotice.objects.exists())

    def test_revoked_role(self):
        self.event(self.admin,'PLATFORM_ADMIN','APPROVE')
        PlatformRoleAssignment.objects.filter(pk=self.dev_role.pk).update(is_active=False)
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get('/api/platform/developer/notifications/').status_code,403)

    def test_csrf(self):
        self.event(self.admin,'PLATFORM_ADMIN','APPROVE')
        notice=PlatformEventNotice.objects.get(assignment=self.dev_role)
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.dev)
        self.assertEqual(client.post(f'/api/platform/developer/notifications/events/{notice.pk}/read/').status_code,403)
