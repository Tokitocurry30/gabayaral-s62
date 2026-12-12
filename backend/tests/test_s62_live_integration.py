from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from schools.models import School, SchoolMembership, SchoolRoleAssignment
from academics.models import GradeLevelSpace, SchoolManagementHistory
from config.frontend_views import LIVE_SCHOOL_PAGES, SCHOOL_WORKSPACE_PAGES


@override_settings(GABAYARAL_ENVIRONMENT="TESTING")
class LiveIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = School.objects.create(name="First school", code="LIVE_FIRST")
        cls.other = School.objects.create(name="Second school", code="LIVE_SECOND")
        cls.admin = get_user_model().objects.create_user(email="live-admin@example.invalid", password="C9!Live-test-only#Q4", is_active=True)
        for school in (cls.school, cls.other):
            membership = SchoolMembership.objects.create(school=school, user=cls.admin, status="ACTIVE")
            SchoolRoleAssignment.objects.create(membership=membership, role="SCHOOL_ADMIN", is_active=True)
        cls.teacher = get_user_model().objects.create_user(email="live-teacher@example.invalid", password="C9!Live-test-only#Q4", is_active=True)
        m = SchoolMembership.objects.create(school=cls.school, user=cls.teacher, status="ACTIVE")
        SchoolRoleAssignment.objects.create(membership=m, role="TEACHER", is_active=True)

    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()
        for filename in ("dashboard.html", *LIVE_SCHOOL_PAGES):
            path = self.root / "pages" / "school-admin" / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('<html><head><meta content="s62-v1" name="gabayaral-live"></head><body><script>prototype()</script><h1>Live</h1></body></html>', encoding="utf-8")
        patcher = patch("config.frontend_views.FRONTEND_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def select(self, client, school):
        return client.post("/api/auth/select-school/", {"school_id": school.pk}, content_type="application/json")

    def test_all_live_pages_deny_anonymous_and_wrong_role(self):
        for name in ("dashboard.html", *LIVE_SCHOOL_PAGES):
            self.assertEqual(self.client.get("/pages/school-admin/" + name).status_code, 401)
        self.client.force_login(self.teacher)
        self.assertEqual(self.select(self.client, self.school).status_code, 200)
        for name in ("dashboard.html", *LIVE_SCHOOL_PAGES):
            self.assertEqual(self.client.get("/pages/school-admin/" + name).status_code, 403)

    def test_authorized_pages_load_only_live_scripts(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.select(self.client, self.school).status_code, 200)
        for name in ("dashboard.html", *LIVE_SCHOOL_PAGES):
            response = self.client.get("/pages/school-admin/" + name)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "prototype()")
            script = "school-workspace.js" if name in SCHOOL_WORKSPACE_PAGES else "school-bulletins.js" if name == "announcements.html" else "school-admin-live.js"
            self.assertContains(response, "/assets/js/" + script)
            self.assertIn("script-src 'self'", response["Content-Security-Policy"])
            self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(self.client.get("/pages/school-admin/unregistered.html").status_code, 404)

    def test_stale_school_context_cannot_create_record(self):
        self.client.force_login(self.admin)
        self.select(self.client, self.other)
        response = self.client.post("/api/academics/grade-levels/", {"name":"Stale record"}, content_type="application/json", HTTP_X_GABAYARAL_SCHOOL=str(self.school.pk))
        self.assertEqual(response.status_code, 409)
        self.assertFalse(GradeLevelSpace.objects.filter(name="Stale record").exists())

    def test_live_mutations_require_csrf_and_are_school_scoped(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        token=client.get("/api/auth/csrf/").json()["csrfToken"]
        self.assertEqual(client.post("/api/auth/select-school/", {"school_id":self.school.pk}, content_type="application/json", HTTP_X_CSRFTOKEN=token).status_code, 200)
        path="/api/academics/grade-levels/"
        headers={"HTTP_X_CSRFTOKEN":token, "HTTP_X_GABAYARAL_SCHOOL":str(self.school.pk)}
        self.assertEqual(client.post(path, {"name":"Grade test"}, content_type="application/json", HTTP_X_GABAYARAL_SCHOOL=str(self.school.pk)).status_code, 403)
        response=client.post(path, {"name":"Grade test"}, content_type="application/json", **headers)
        self.assertEqual(response.status_code, 201)
        pk=response.json()["grade_level"]["id"]
        change=f"/api/academics/management/grade-levels/{pk}/"
        for body in ({"action":"EDIT","name":"Grade revised","reason":"Test edit"},{"action":"ARCHIVE","reason":"Test archive"},{"action":"RESTORE","reason":"Test restore"}):
            self.assertEqual(client.post(change,body,content_type="application/json",**headers).status_code,200)
        self.assertEqual(SchoolManagementHistory.objects.filter(school=self.school,resource_id=pk).count(),3)
        self.assertFalse(GradeLevelSpace.objects.filter(school=self.other).exists())
        self.assertTrue(GradeLevelSpace.objects.get(pk=pk).is_active)
