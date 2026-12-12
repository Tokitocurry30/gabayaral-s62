from . import test_releases_s5c4
from .models import GovernanceRequest, QualityAssuranceRecord


class DeploymentTests(test_releases_s5c4.ReleaseTests):
    # Reuse the fixture and helpers but also run inherited release regressions.
    def request_release(self):
        release=self.create()
        response=self.post(self.owner,'developer/requests/',{'request_type':'DEPLOYMENT','title':'Production release','reason':'Approved plan requested','release_id':release['id']})
        self.assertEqual(response.status_code,201,response.content)
        return response.json()['request']['id']

    def approve(self, pk):
        return self.post(self.admin,f'admin/requests/{pk}/review/',{'decision':'APPROVE','reason':'Independent review'})

    def test_deployment_lifecycle(self):
        pk=self.request_release()
        self.assertEqual(self.approve(pk).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/requests/{pk}/result/',{'result':'SUCCESS','reason':'Recorded test operation','confirm_manual_result':True}).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/deployments/{pk}/validate/',{'result':'PASSED','reason':'Manual checks recorded'}).status_code,200)
        self.assertEqual(GovernanceRequest.objects.get(pk=pk).deployment_validation['mode'],'MANUAL_ATTESTATION')

    def test_legacy_request_blocked(self):
        response=self.post(self.owner,'developer/requests/',{'request_type':'DEPLOYMENT','title':'Legacy','reason':'Request','release_version':'1.0'})
        self.assertEqual(response.status_code,400)
        r=GovernanceRequest.objects.create(request_type='DEPLOYMENT',requested_by=self.owner,title='Legacy',reason='Legacy',release_version='1.0')
        self.assertEqual(self.approve(r.pk).status_code,409)

    def test_stale_after_approval(self):
        pk=self.request_release(); self.assertEqual(self.approve(pk).status_code,200)
        QualityAssuranceRecord.objects.create(change=self.change,revision=1,actor=self.owner,test_type='SECURITY',environment='STAGING',result='FAILED',findings='Failure')
        self.assertEqual(self.post(self.owner,f'developer/requests/{pk}/result/',{'result':'SUCCESS','reason':'Manual report','confirm_manual_result':True}).status_code,409)

    def test_other_developer_denied(self):
        pk=self.request_release(); self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/api/platform/developer/deployments/{pk}/').status_code,404)

    def test_cancel_then_no_execution(self):
        pk=self.request_release(); self.assertEqual(self.approve(pk).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/deployments/{pk}/cancel/',{'reason':'Withdraw authorization'}).status_code,200)
        self.assertEqual(self.post(self.owner,f'developer/requests/{pk}/result/',{'result':'SUCCESS','reason':'Manual report','confirm_manual_result':True}).status_code,409)
