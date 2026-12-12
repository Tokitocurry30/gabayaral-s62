from . import test_deployments_s5c5
from .models import RollbackRecord


class RollbackTests(test_deployments_s5c5.DeploymentTests):
    def failed_deployment(self):
        pk=self.request_release()
        self.assertEqual(self.approve(pk).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/requests/{pk}/result/',{'result':'FAILED','reason':'Manual failure','confirm_manual_result':True}).status_code,200)
        return pk

    def create_rollback(self, pk):
        response=self.post(self.owner,'developer/rollbacks/',{'deployment_id':pk,'reason':'Failure recorded','plan':'Use authorized previous version'})
        self.assertEqual(response.status_code,201,response.content)
        return response.json()['rollback']['id']

    def test_rollback_lifecycle(self):
        pk=self.create_rollback(self.failed_deployment())
        self.assertEqual(self.post(self.admin,f'admin/rollbacks/{pk}/review/',{'decision':'APPROVE','reason':'Independent review'}).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/rollbacks/{pk}/result/',{'result':'SUCCESS','reason':'Manual result','confirm_manual_result':True}).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/rollbacks/{pk}/validate/',{'result':'PASSED','reason':'Manual validation'}).status_code,200)
        self.assertEqual(RollbackRecord.objects.get(pk=pk).status,'VALIDATED')

    def test_rollback_before_approval(self):
        pk=self.create_rollback(self.failed_deployment())
        self.assertEqual(self.post(self.owner,f'developer/rollbacks/{pk}/result/',{'result':'SUCCESS','reason':'Manual report','confirm_manual_result':True}).status_code,409)

    def test_rollback_isolation(self):
        pk=self.create_rollback(self.failed_deployment())
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/api/platform/developer/rollbacks/{pk}/').status_code,404)

    def test_rollback_duplicate(self):
        deployment=self.failed_deployment(); self.create_rollback(deployment)
        self.assertEqual(self.post(self.owner,'developer/rollbacks/',{'deployment_id':deployment,'reason':'Duplicate','plan':'Plan'}).status_code,409)

    def test_rollback_without_failure(self):
        pk=self.request_release()
        self.assertEqual(self.post(self.owner,'developer/rollbacks/',{'deployment_id':pk,'reason':'Request','plan':'Plan'}).status_code,409)
