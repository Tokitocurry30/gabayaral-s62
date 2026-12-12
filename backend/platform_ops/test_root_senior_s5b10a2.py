from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase
from accounts.models import PlatformRoleAssignment
from .models import PlatformRoleHistory


class RootSeniorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.root = users.create_user(email='root@s5b10a2.example.invalid', password='Q7!mV4#zK9@pR2', is_superuser=True, is_staff=True, is_email_verified=True)
        cls.target = users.create_user(email='target@s5b10a2.example.invalid', password='Q7!mV4#zK9@pR2', is_email_verified=True)
        cls.admin = users.create_user(email='admin@s5b10a2.example.invalid', password='Q7!mV4#zK9@pR2', is_email_verified=True)
        cls.admin_role = PlatformRoleAssignment.objects.create(user=cls.admin, role='PLATFORM_ADMIN', is_active=True)

    def authorize(self, actor=None, target=None, confirm=True):
        call_command('authorize_senior_admin', actor_email=(actor or self.root).email, target_email=(target or self.target).email, reason='Approved appointment', confirm=confirm)

    def test_appointment(self):
        self.authorize()
        record = PlatformRoleAssignment.objects.get(user=self.target)
        self.assertTrue(record.is_senior and record.is_active)
        self.assertEqual(record.authorization_history.get().actor_role, 'ROOT_OPERATOR')

    def test_promotion(self):
        self.authorize(target=self.admin)
        self.admin_role.refresh_from_db()
        self.assertTrue(self.admin_role.is_senior)
        self.assertEqual(self.admin_role.authorization_history.get().action, 'PROMOTE_SENIOR')

    def test_regular_admin_denied(self):
        with self.assertRaises(CommandError): self.authorize(actor=self.admin)
        self.assertFalse(PlatformRoleAssignment.objects.filter(user=self.target).exists())

    def test_self_elevation_denied(self):
        with self.assertRaises(CommandError): self.authorize(target=self.root)

    def test_confirmation_required(self):
        with self.assertRaises(CommandError): self.authorize(confirm=False)

    def test_duplicate_denied(self):
        self.authorize()
        with self.assertRaises(CommandError): self.authorize()
        self.assertEqual(PlatformRoleHistory.objects.count(), 1)

    def test_revoked_admin_denied(self):
        self.admin_role.is_active = False
        self.admin_role.save(update_fields=['is_active'])
        with self.assertRaises(CommandError): self.authorize(target=self.admin)
