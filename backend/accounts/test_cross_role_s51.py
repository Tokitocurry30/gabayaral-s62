"""Six-role HTTP authorization smoke tests; run with Django's test runner."""
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.utils import timezone
from accounts.models import PlatformRoleAssignment
from schools.models import School, SchoolMembership, SchoolRoleAssignment

ROUTES = {
    'PLATFORM_ADMIN': '/api/platform/admin/dashboard/',
    'PLATFORM_DEVELOPER': '/api/platform/developer/dashboard/',
    'SCHOOL_ADMIN': '/api/auth/school-admin/dashboard/',
    'TEACHER': '/api/dashboard/teacher/',
    'STUDENT': '/api/dashboard/student/',
    'PARENT': '/api/dashboard/parent/',
}

class CrossRoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = School.objects.create(name='S51 School', code='S51A')
        cls.other = School.objects.create(name='S51 Other', code='S51B')
        cls.users = {}
        cls.members = {}
        for role in ROUTES:
            user = get_user_model().objects.create_user(email=f'{role.lower()}@s51.example.invalid', password='S51-test-only!Password42', is_active=True, is_email_verified=True, email_verified_at=timezone.now())
            cls.users[role] = user
            if role.startswith('PLATFORM_'):
                PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
            else:
                m = SchoolMembership.objects.create(user=user, school=cls.school, status='ACTIVE')
                SchoolRoleAssignment.objects.create(membership=m, role=role, is_active=True)
                cls.members[role] = m

    def client_for(self, role, school=None):
        client = Client()
        client.force_login(self.users[role])
        session = client.session
        session['active_school_id'] = (school or self.school).pk
        session.save()
        return client

    def test_anonymous_matrix(self):
        for path in ROUTES.values():
            with self.subTest(path=path):
                self.assertEqual(Client().get(path).status_code, 401)

    def test_six_role_matrix(self):
        for role in ROUTES:
            client = self.client_for(role)
            for target, path in ROUTES.items():
                with self.subTest(role=role, target=target):
                    self.assertEqual(client.get(path).status_code, 200 if role == target else 403)

    def test_cross_school_context(self):
        for role in self.members:
            with self.subTest(role=role):
                self.assertEqual(self.client_for(role, self.other).get(ROUTES[role]).status_code, 403)

    def test_school_selection_denied(self):
        client = self.client_for('STUDENT')
        response = client.post('/api/auth/select-school/', {'school_id': self.other.pk}, content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(client.session.get('active_school_id'), self.school.pk)

    def test_suspended_memberships(self):
        for role, member in self.members.items():
            with self.subTest(role=role):
                client = self.client_for(role)
                SchoolMembership.objects.filter(pk=member.pk).update(status='SUSPENDED')
                self.assertEqual(client.get(ROUTES[role]).status_code, 403)

    def test_revoked_school_roles(self):
        for role, member in self.members.items():
            with self.subTest(role=role):
                client = self.client_for(role)
                SchoolRoleAssignment.objects.filter(membership=member).update(is_active=False)
                self.assertEqual(client.get(ROUTES[role]).status_code, 403)

    def test_revoked_platform_roles(self):
        for role in ('PLATFORM_ADMIN', 'PLATFORM_DEVELOPER'):
            with self.subTest(role=role):
                client = self.client_for(role)
                PlatformRoleAssignment.objects.filter(user=self.users[role]).update(is_active=False)
                self.assertEqual(client.get(ROUTES[role]).status_code, 403)

    def test_inactive_school(self):
        School.objects.filter(pk=self.school.pk).update(is_active=False)
        for role in self.members:
            with self.subTest(role=role):
                self.assertEqual(self.client_for(role).get(ROUTES[role]).status_code, 403)

    def test_login_logout(self):
        client = Client()
        response = client.post('/api/auth/login/', {'email': self.users['STUDENT'].email, 'password': 'S51-test-only!Password42'}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get('/api/auth/me/').status_code, 200)
        self.assertEqual(client.post('/api/auth/logout/').status_code, 200)
        self.assertEqual(client.get('/api/auth/me/').status_code, 401)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users['STUDENT'])
        self.assertEqual(client.post('/api/auth/select-school/', {'school_id': self.school.pk}, content_type='application/json').status_code, 403)
