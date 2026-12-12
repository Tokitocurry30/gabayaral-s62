from django.test import SimpleTestCase, RequestFactory, override_settings
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from django.http import Http404, JsonResponse
from config.frontend_views import workspace_entry

@override_settings(GABAYARAL_ENVIRONMENT="TESTING")
class WorkspaceEntryTests(SimpleTestCase):
    def req(self, authenticated=True, active=True):
        r = RequestFactory().get("/s61/workspace/TEACHER/")
        r.user = SimpleNamespace(is_authenticated=authenticated, is_active=active)
        r.session = {"active_school_id": 7}
        return r

    def test_anonymous(self):
        self.assertEqual(workspace_entry(self.req(False), "TEACHER").status_code, 401)

    def test_inactive(self):
        self.assertEqual(workspace_entry(self.req(active=False), "TEACHER").status_code, 403)

    def test_unknown_role(self):
        with self.assertRaises(Http404): workspace_entry(self.req(), "OTHER")

    @override_settings(GABAYARAL_ENVIRONMENT="PRODUCTION")
    def test_production_denied(self):
        with self.assertRaises(Http404): workspace_entry(self.req(), "TEACHER")

    @patch("config.frontend_views.active_memberships")
    def test_school_role_denied(self, memberships):
        memberships.return_value.filter.return_value.select_related.return_value.first.return_value = None
        self.assertEqual(workspace_entry(self.req(), "TEACHER").status_code, 403)

    @patch("config.frontend_views.active_memberships")
    def test_school_role_allowed(self, memberships):
        memberships.return_value.filter.return_value.select_related.return_value.first.return_value = SimpleNamespace(school=SimpleNamespace(name="Demo <school>"))
        response = workspace_entry(self.req(), "TEACHER")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Demo &lt;school&gt;", response.content)
        memberships.return_value.filter.assert_called_once_with(school_id=7, role_assignments__role="TEACHER", role_assignments__is_active=True)

    @patch("config.frontend_views.get_platform_role")
    def test_platform_denied(self, guard):
        guard.return_value = (None, JsonResponse({}, status=403))
        self.assertEqual(workspace_entry(self.req(), "PLATFORM_ADMIN").status_code, 403)

    @patch("config.frontend_views.get_platform_role")
    def test_platform_allowed(self, guard):
        guard.return_value = (object(), None)
        self.assertEqual(workspace_entry(self.req(), "PLATFORM_DEVELOPER").status_code, 200)
