from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import MaintenanceAnnouncement, PlatformNoticeRead


class PlatformAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'), ('other','PLATFORM_ADMIN'), ('dev','PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5b9.example.invalid', password='Original!1234')
            PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
            setattr(cls, name, user)
        for name, audience, status in [('admin_notice','PLATFORM_ADMINISTRATORS','PUBLISHED'),('dev_notice','PLATFORM_DEVELOPERS','PUBLISHED'),('draft','PLATFORM_ADMINISTRATORS','DRAFT'),('retired','PLATFORM_ADMINISTRATORS','RETIRED'),('school_notice','ALL_SCHOOL_WORKSPACES','PUBLISHED')]:
            setattr(cls, name, MaintenanceAnnouncement.objects.create(title=name, message='Test notice', category='SERVICE_INFORMATION', audience=audience, status=status, created_by=cls.admin, published_at=timezone.now() if status!='DRAFT' else None))

    def url(self, suffix):
        return '/api/platform/admin/'+suffix

    def test_anonymous(self):
        self.assertEqual(self.client.get(self.url('notifications/')).status_code,401)

    def test_role_scope(self):
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(self.url('notifications/')).status_code,403)
        self.assertEqual(self.client.get('/api/platform/developer/notifications/').json()['total'],1)

    def test_notice_visibility(self):
        self.client.force_login(self.admin)
        rows = self.client.get(self.url('notifications/')).json()
        self.assertEqual([n['id'] for n in rows['notifications']], [self.admin_notice.pk])
        self.assertEqual(rows['unread_count'],1)
        self.assertEqual(self.client.post(self.url(f'notifications/{self.dev_notice.pk}/read/')).status_code,404)

    def test_read_isolation_and_idempotence(self):
        self.client.force_login(self.admin)
        for _ in range(2):
            self.assertEqual(self.client.post(self.url(f'notifications/{self.admin_notice.pk}/read/')).status_code,200)
        self.assertEqual(PlatformNoticeRead.objects.count(),1)
        self.assertEqual(self.client.get(self.url('notifications/unread-count/')).json()['unread_count'],0)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url('notifications/unread-count/')).json()['unread_count'],1)

    def test_mark_all(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(self.url('notifications/read-all/')).json()['unread_count'],0)
        self.assertEqual(PlatformNoticeRead.objects.count(),1)

    def test_profile_allowlist(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.patch(self.url('profile/'),{'is_senior':True},content_type='application/json').status_code,400)
        self.assertEqual(self.client.patch(self.url('profile/'),{'first_name':'Alex'},content_type='application/json').status_code,200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.first_name,'Alex')

    def test_password(self):
        self.client.force_login(self.admin)
        data={'current_password':'bad','new_password':'Replacement!5678','confirm_password':'Replacement!5678'}
        self.assertEqual(self.client.post(self.url('change-password/'),data,content_type='application/json').status_code,400)
        data['current_password']='Original!1234'
        self.assertEqual(self.client.post(self.url('change-password/'),data,content_type='application/json').status_code,200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(data['new_password']))
        self.assertEqual(self.client.get(self.url('profile/')).status_code,200)

    def test_revocation(self):
        self.client.force_login(self.admin)
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.client.get(self.url('profile/')).status_code,403)

    def test_csrf(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(self.url('notifications/read-all/')).status_code,403)
