from accounts.models import PlatformRoleAssignment
from .models import GovernanceRequest, RollbackRecord, PlatformRoleHistory
from . import test_rollbacks_s5c6


class ApprovalFreshnessTests(test_rollbacks_s5c6.RollbackTests):
    def revoke(self):
        PlatformRoleAssignment.objects.filter(user=self.admin, role='PLATFORM_ADMIN').update(is_active=False)

    def approved_rollback(self):
        pk = self.create_rollback(self.failed_deployment())
        self.assertEqual(self.post(self.admin, f'admin/rollbacks/{pk}/review/', {'decision':'APPROVE','reason':'Independent review'}).status_code, 200)
        return pk

    def result(self, pk):
        return self.post(self.owner, f'developer/rollbacks/{pk}/result/', {'result':'SUCCESS','reason':'Manual result','confirm_manual_result':True})

    def test_revoked_rollback_approver_blocks_result(self):
        pk = self.approved_rollback()
        self.revoke()
        self.assertEqual(self.result(pk).status_code, 409)
        self.assertEqual(RollbackRecord.objects.get(pk=pk).status, 'APPROVED')

    def test_revoked_rollback_approver_blocks_validation(self):
        pk = self.approved_rollback()
        self.assertEqual(self.result(pk).status_code, 200)
        self.revoke()
        self.assertEqual(self.post(self.owner, f'developer/rollbacks/{pk}/validate/', {'result':'PASSED','reason':'Manual validation'}).status_code, 409)
        self.assertEqual(RollbackRecord.objects.get(pk=pk).status, 'RESULT_RECORDED')

    def test_revoked_deployment_approver_blocks_validation(self):
        pk = self.request_release()
        self.assertEqual(self.approve(pk).status_code, 200)
        self.assertEqual(self.post(self.owner, f'developer/requests/{pk}/result/', {'result':'SUCCESS','reason':'Manual result','confirm_manual_result':True}).status_code, 200)
        self.revoke()
        self.assertEqual(self.post(self.owner, f'developer/deployments/{pk}/validate/', {'result':'PASSED','reason':'Manual validation'}).status_code, 409)
        self.assertFalse(GovernanceRequest.objects.get(pk=pk).deployment_validation)

    def test_recorded_revocation_blocks_surviving_rollback_approval(self):
        pk = self.approved_rollback()
        assignment = PlatformRoleAssignment.objects.get(user=self.admin, role='PLATFORM_ADMIN')
        PlatformRoleHistory.objects.create(assignment=assignment, actor=self.admin, action='REVOKE_ADMIN', previous_active=True, new_active=False, reason='Test historical revocation')
        # Simulate inconsistent legacy data: role remains active despite the recorded revocation.
        self.assertEqual(self.result(pk).status_code, 409)
        self.assertEqual(RollbackRecord.objects.get(pk=pk).status, 'APPROVED')
