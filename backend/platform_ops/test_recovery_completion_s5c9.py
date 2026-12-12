from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from .models import BackupRecord, RecoveryRecord, RecoveryHistory


class RecoveryCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in [('admin','PLATFORM_ADMIN'),('dev','PLATFORM_DEVELOPER'),('other','PLATFORM_DEVELOPER')]:
            user=get_user_model().objects.create_user(email=f'{name}@s5c9.example.invalid',password='Test-only!1234')
            PlatformRoleAssignment.objects.create(user=user,role=role,is_active=True)
            setattr(cls,name,user)
        sha='a'*64
        b=BackupRecord.objects.create(reference='LOCALPG-'+'b'*32,environment='DEVELOPMENT',outcome='SUCCESS',observed_at=timezone.now(),evidence_reference='LOCALPG_SHA256:'+sha,recorded_by=cls.admin)
        cls.case=RecoveryRecord.objects.create(backup=b,concern='Local rehearsal',environment='DEVELOPMENT',priority='HIGH',created_by=cls.admin,assigned_to=cls.dev,authorized_by=cls.admin,authorized_at=timezone.now(),status='VALIDATION_SUBMITTED',execution_reference='gabayaral_restore_test',validation={'archive_sha256':sha,'migration_rows':10,'scratch_database':'gabayaral_restore_test','check':'RESTORE_AND_MIGRATION_TABLE_ONLY'})

    def call(self,user,role,action='',data=None):
        self.client.force_login(user)
        path=f'/api/platform/{role}/recovery/{self.case.pk}/'+action
        return self.client.get(path) if data is None else self.client.post(path,data,content_type='application/json')

    def review(self,**overrides):
        return self.call(self.admin,'admin','validation-review/',{'decision':'ACCEPT','reason':'Reviewed rehearsal','integrity_reviewed':True,'integrity_evidence':'Compared restored records in scratch database',**overrides})

    def test_detail_isolation(self):
        self.assertEqual(self.call(self.other,'developer').status_code,404)
        self.assertEqual(self.call(self.dev,'developer').status_code,200)
        self.assertNotIn('history',self.call(self.dev,'developer').json())
        self.assertIn('history',self.call(self.admin,'admin').json())

    def test_accept_and_repeat(self):
        self.assertEqual(self.review().status_code,200)
        self.case.refresh_from_db()
        self.assertEqual(self.case.status,'CLOSED')
        self.assertEqual(self.case.validation['integrity_review']['scope'],'LOCAL_REHEARSAL_ONLY')
        self.assertEqual(self.review().status_code,409)

    def test_missing_integrity_evidence(self):
        self.assertEqual(self.review(integrity_reviewed=False).status_code,400)
        self.assertEqual(self.review(integrity_evidence='').status_code,400)

    def test_return_preserves_evidence(self):
        self.assertEqual(self.review(decision='RETURN').status_code,200)
        self.case.refresh_from_db()
        self.assertEqual(self.case.status,'REVISION_REQUIRED')
        self.assertIsNone(self.case.authorized_by_id)
        self.assertEqual(self.case.validation,{})
        self.assertTrue(RecoveryHistory.objects.filter(recovery=self.case,action='RETURN_EVIDENCE',snapshot__validation__migration_rows=10).exists())

    def test_revoked_approver(self):
        reviewer=get_user_model().objects.create_user(email='reviewer@s5c9.example.invalid',password='Test-only!1234')
        PlatformRoleAssignment.objects.create(user=reviewer,role='PLATFORM_ADMIN',is_active=True)
        PlatformRoleAssignment.objects.filter(user=self.admin).update(is_active=False)
        self.assertEqual(self.call(reviewer,'admin','validation-review/',{'decision':'ACCEPT','reason':'Reviewed','integrity_reviewed':True,'integrity_evidence':'Test evidence'}).status_code,409)

    def test_bad_checksum(self):
        self.case.validation={**self.case.validation,'archive_sha256':'c'*64}
        self.case.save(update_fields=['validation'])
        self.assertEqual(self.review().status_code,409)
