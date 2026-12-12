from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase
from accounts.models import PlatformRoleAssignment


class AdminRevocationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ('senior', 'peer', 'regular', 'root'):
            user = get_user_model().objects.create_user(email=f'{name}@s5b10a3.example.invalid', password='Q7!mV4#zK9@pR2', is_superuser=name=='root')
            setattr(cls, name, user)
            if name != 'root':
                setattr(cls, name+'_role', PlatformRoleAssignment.objects.create(user=user, role='PLATFORM_ADMIN', is_active=True, is_senior=name in ('senior','peer')))

    def revoke(self, actor, target):
        self.client.force_login(actor)
        return self.client.post(f'/api/platform/admin/role-authorizations/{target.pk}/revoke/', {'reason':'Approved removal'}, content_type='application/json')

    def root_revoke(self, target):
        call_command('revoke_platform_admin', actor_email=self.root.email, assignment_id=target.pk, reason='Approved removal', confirm=True)

    def test_regular_denied(self):
        self.assertEqual(self.revoke(self.regular,self.peer_role).status_code,403)

    def test_senior_revokes_regular(self):
        self.assertEqual(self.revoke(self.senior,self.regular_role).status_code,200)
        self.regular_role.refresh_from_db()
        self.assertFalse(self.regular_role.is_active)
        self.assertEqual(self.regular_role.authorization_history.get().action,'REVOKE_ADMIN')

    def test_senior_revokes_peer(self):
        self.assertEqual(self.revoke(self.senior,self.peer_role).status_code,200)
        self.peer_role.refresh_from_db()
        self.assertFalse(self.peer_role.is_senior)

    def test_self_denied(self):
        self.assertEqual(self.revoke(self.senior,self.senior_role).status_code,403)

    def test_root_last_senior_guard(self):
        self.root_revoke(self.peer_role)
        with self.assertRaises(CommandError): self.root_revoke(self.senior_role)
        self.senior_role.refresh_from_db()
        self.assertTrue(self.senior_role.is_active)

    def test_inactive_peer_not_counted(self):
        self.peer.is_active=False
        self.peer.save(update_fields=['is_active'])
        with self.assertRaises(CommandError): self.root_revoke(self.senior_role)

    def test_last_admin_guard(self):
        PlatformRoleAssignment.objects.filter(pk__in=[self.peer_role.pk,self.senior_role.pk]).update(is_active=False)
        with self.assertRaises(CommandError): self.root_revoke(self.regular_role)
