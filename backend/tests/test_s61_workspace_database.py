from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from schools.models import School, SchoolMembership, SchoolRoleAssignment

SCHOOL = ("SCHOOL_ADMIN", "TEACHER", "STUDENT", "PARENT")
PLATFORM = ("PLATFORM_ADMIN", "PLATFORM_DEVELOPER")
ROLES = SCHOOL + PLATFORM
PASSWORD = "Q7!mV4#zK9@pR2"

@override_settings(GABAYARAL_ENVIRONMENT="TESTING")
class WorkspaceDatabaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = School.objects.create(name="S61 isolated school", code="S61WS_TEST")
        cls.other = School.objects.create(name="S61 other school", code="S61WS_OTHER")
        cls.users = {}
        for key in ROLES + ("DUAL", "NONE"):
            user = get_user_model().objects.create_user(
                email=key.lower()+"@s61workspace.example.invalid", password=PASSWORD,
                is_active=True, is_email_verified=True, email_verified_at=timezone.now())
            cls.users[key] = user
            roles = ("TEACHER", "PLATFORM_DEVELOPER") if key == "DUAL" else (() if key == "NONE" else (key,))
            for role in roles:
                if role in SCHOOL:
                    membership = SchoolMembership.objects.create(user=user, school=cls.school, status="ACTIVE")
                    SchoolRoleAssignment.objects.create(membership=membership, role=role, is_active=True)
                else:
                    PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)

    def post(self, client, path, data):
        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        return client.post(path, data, content_type="application/json", HTTP_X_CSRFTOKEN=token)

    def signed_in(self, key):
        client = Client(enforce_csrf_checks=True)
        response = self.post(client, "/api/auth/login/", {"email": self.users[key].email, "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        return client

    def select(self, client, school):
        return self.post(client, "/api/auth/select-school/", {"school_id": school.pk})

    def entry(self, client, role):
        return client.get("/s61/workspace/"+role+"/")

    def discover(self, client, school_roles, platform_roles):
        schools = client.get("/api/auth/schools/")
        platform = client.get("/api/platform/me/")
        self.assertEqual(schools.status_code, 200)
        self.assertEqual(platform.status_code, 200)
        rows = schools.json()["schools"]
        self.assertEqual(len(rows), bool(school_roles))
        if school_roles:
            self.assertEqual(rows[0]["id"], self.school.pk)
            self.assertCountEqual(rows[0]["roles"], school_roles)
        self.assertCountEqual(platform.json()["platform_roles"], platform_roles)

    def test_six_role_matrix(self):
        for role in ROLES:
            with self.subTest(role=role):
                c = self.signed_in(role)
                self.discover(c, [role] if role in SCHOOL else [], [role] if role in PLATFORM else [])
                self.assertIsNone(c.get("/api/auth/me/").json()["active_school_id"])
                if role in SCHOOL:
                    self.assertEqual(self.entry(c, role).status_code, 403)
                    self.assertEqual(self.select(c, self.school).status_code, 200)
                for target in ROLES:
                    self.assertEqual(self.entry(c, target).status_code, 200 if role == target else 403, (role,target))

    def test_dual_role_discovery_and_entry(self):
        c = self.signed_in("DUAL")
        self.discover(c, ["TEACHER"], ["PLATFORM_DEVELOPER"])
        self.assertEqual(self.entry(c, "TEACHER").status_code, 403)
        self.assertEqual(self.entry(c, "PLATFORM_DEVELOPER").status_code, 200)
        self.assertEqual(self.select(c, self.school).status_code, 200)
        self.assertEqual(self.entry(c, "TEACHER").status_code, 200)
        self.assertEqual(self.entry(c, "PLATFORM_DEVELOPER").status_code, 200)
        self.assertEqual(self.entry(c, "PLATFORM_ADMIN").status_code, 403)
        self.assertEqual(self.entry(c, "SCHOOL_ADMIN").status_code, 403)

    def test_denied_school_preserves_context(self):
        c = self.signed_in("TEACHER")
        self.assertEqual(self.select(c, self.school).status_code, 200)
        self.assertEqual(self.select(c, self.other).status_code, 403)
        self.assertEqual(c.get("/api/auth/me/").json()["active_school_id"], self.school.pk)

    def test_revocation_blocks_existing_session(self):
        c = self.signed_in("DUAL")
        self.assertEqual(self.select(c, self.school).status_code, 200)
        SchoolRoleAssignment.objects.filter(membership__user=self.users["DUAL"]).update(is_active=False)
        PlatformRoleAssignment.objects.filter(user=self.users["DUAL"]).update(is_active=False)
        self.assertEqual(self.entry(c, "TEACHER").status_code, 403)
        self.assertEqual(self.entry(c, "PLATFORM_DEVELOPER").status_code, 403)

    def test_unassigned_and_logout(self):
        c = self.signed_in("NONE")
        self.discover(c, [], [])
        for role in ROLES:
            self.assertEqual(self.entry(c, role).status_code, 403)
        self.assertEqual(self.post(c, "/api/auth/logout/", {}).status_code, 200)
        self.assertEqual(self.entry(c, "TEACHER").status_code, 401)

    def test_suspended_membership(self):
        c = self.signed_in("TEACHER")
        self.assertEqual(self.select(c, self.school).status_code, 200)
        SchoolMembership.objects.filter(user=self.users["TEACHER"]).update(status="SUSPENDED")
        self.assertEqual(self.entry(c, "TEACHER").status_code, 403)
