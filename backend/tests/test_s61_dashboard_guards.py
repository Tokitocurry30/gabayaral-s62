from django.test import SimpleTestCase, RequestFactory, override_settings
from django.http import JsonResponse, Http404
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from config.frontend_views import guarded_dashboard, DASHBOARD_FILES

@override_settings(GABAYARAL_ENVIRONMENT="TESTING")
class DashboardGuardTests(SimpleTestCase):
    def test_each_role_delegates_to_server_guard(self):
        for role in DASHBOARD_FILES:
            with self.subTest(role=role), patch("config.frontend_views.checked_workspace", return_value=JsonResponse({}, status=403)) as guard:
                request = RequestFactory().get("/")
                self.assertEqual(guarded_dashboard(request, role).status_code, 403)
                guard.assert_called_once_with(request, role)

    def test_authorized_preview_disables_prototype_actions(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            file = root / DASHBOARD_FILES["TEACHER"]
            file.parent.mkdir(parents=True)
            file.write_text('<html><body><script>demo()</script><h1>Teacher</h1></body></html>', encoding='utf-8')
            with patch("config.frontend_views.FRONTEND_ROOT", root), patch("config.frontend_views.checked_workspace", return_value=JsonResponse({})):
                response = guarded_dashboard(RequestFactory().get("/"), "TEACHER")
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"sample content", response.content)
                self.assertIn(b"inert", response.content)
                self.assertNotIn(b"demo()", response.content)
                self.assertEqual(response["Cache-Control"], "no-store")

    @override_settings(GABAYARAL_ENVIRONMENT="PRODUCTION")
    def test_production_denied(self):
        with self.assertRaises(Http404):
            guarded_dashboard(RequestFactory().get("/"), "TEACHER")
