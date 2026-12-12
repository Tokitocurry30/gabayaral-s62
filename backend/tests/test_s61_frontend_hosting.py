
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from django.urls import resolve

from config.frontend_views import public_frontend, PUBLIC_FILES


@override_settings(GABAYARAL_ENVIRONMENT="TESTING")
class S61FrontendHostingTests(SimpleTestCase):

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)

        root = Path(folder.name).resolve()

        for name in PUBLIC_FILES:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("test public fixture", encoding="utf-8")

        (root / ".env").write_text("private fixture")

        patcher = patch("config.frontend_views.FRONTEND_ROOT", root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_public_routes(self):
        for url in ["/"] + ["/" + name for name in PUBLIC_FILES]:
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    b"".join(response.streaming_content),
                    b"test public fixture"
                )
                response.close()

    def test_private_paths_not_served(self):
        private_paths = [
            "/.env",
            "/config/settings.py",
            "/pages/school-admin.zip",
            "/assets/js/../.. /.env",
            "/assets/css/../../.env",
            "/index-f2-backup.html",
        ]

        for url in private_paths:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_dashboard_requires_authentication(self):
        response = self.client.get("/pages/teacher/dashboard.html")
        self.assertEqual(response.status_code, 401)

    def test_post_denied(self):
        self.assertEqual(
            self.client.post("/pages/auth/login.html").status_code,
            405
        )

    @override_settings(GABAYARAL_ENVIRONMENT="PRODUCTION")
    def test_production_mount_disabled(self):
        self.assertEqual(self.client.get("/").status_code, 404)

    def test_api_route_preserved(self):
        self.assertNotEqual(
            resolve("/api/auth/csrf/").func,
            public_frontend
        )
