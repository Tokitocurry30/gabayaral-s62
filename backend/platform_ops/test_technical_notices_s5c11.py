from django.contrib.auth import get_user_model
from django.test import TestCase
from django.db import transaction
from accounts.models import PlatformRoleAssignment
from .models import TechnicalDocument, TechnicalDocumentRevision, TechnicalDocumentHistory, PlatformEventNotice

class TechnicalNoticeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user = get_user_model().objects.create_user(email=f'{name}@s5c11.example.invalid',password='TestPassword!123')
            setattr(cls,name,user)
            setattr(cls,name+'_role',PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True))
        doc = TechnicalDocument.objects.create(reference='DOC-TEST',owner=cls.dev)
        cls.rev = TechnicalDocumentRevision.objects.create(document=doc,version=1,title='Private title',category='API',technical_summary='Private summary')

    def event(self, actor):
        return TechnicalDocumentHistory.objects.create(revision=self.rev,actor=actor,action='SUBMIT',reason='Private reason')

    def test_submit_notifies_admin(self):
        self.event(self.dev)
        self.assertEqual(set(PlatformEventNotice.objects.values_list('assignment_id',flat=True)),{self.admin_role.pk})

    def test_review_notifies_owner_only(self):
        self.event(self.admin)
        self.assertEqual(set(PlatformEventNotice.objects.values_list('assignment_id',flat=True)),{self.dev_role.pk})
        self.client.force_login(self.dev)
        result=self.client.get('/api/platform/developer/notifications/').json()
        self.assertEqual(result['unread_count'],1)
        self.assertNotIn('Private',str(result))

    def test_other_cannot_mark_read(self):
        self.event(self.admin)
        n=PlatformEventNotice.objects.get()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(f'/api/platform/developer/notifications/events/{n.pk}/read/').status_code,404)

    def test_inactive_recipient_excluded(self):
        PlatformRoleAssignment.objects.filter(pk=self.dev_role.pk).update(is_active=False)
        self.event(self.admin)
        self.assertFalse(PlatformEventNotice.objects.exists())

    def test_transaction_rollback(self):
        with transaction.atomic():
            self.event(self.dev)
            transaction.set_rollback(True)
        self.assertFalse(PlatformEventNotice.objects.exists())
