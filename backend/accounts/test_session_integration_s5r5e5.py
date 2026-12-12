"""Same-origin HTTP integration checks; all fixtures use Django's test database."""
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone
from accounts.models import PlatformRoleAssignment


class SessionIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'Local-test-only!42'
        cls.user = get_user_model().objects.create_user(
            email='session-e5@example.invalid', password=cls.password,
            is_active=True, is_email_verified=True, email_verified_at=timezone.now())
        PlatformRoleAssignment.objects.create(user=cls.user, role='PLATFORM_DEVELOPER', is_active=True)

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def token(self):
        response = self.client.get('/api/auth/csrf/')
        self.assertEqual(response.status_code, 200)
        return response.json()['csrfToken']

    def login(self, token):
        return self.client.post('/api/auth/login/', {'email': self.user.email, 'password': self.password},
                                content_type='application/json', HTTP_X_CSRFTOKEN=token)

    def test_login_rotation_and_logout(self):
        old = self.token()
        self.assertEqual(self.login(old).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)
        self.assertEqual(self.client.post('/api/auth/logout/', HTTP_X_CSRFTOKEN=old).status_code, 403)
        self.assertEqual(self.client.post('/api/auth/logout/', HTTP_X_CSRFTOKEN=self.token()).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 401)

    def test_cross_origin_login_denied(self):
        token = self.token()
        response = self.client.post('/api/auth/login/', {'email': self.user.email, 'password': self.password},
                                    content_type='application/json', HTTP_X_CSRFTOKEN=token,
                                    HTTP_ORIGIN='https://untrusted.example.invalid')
        self.assertEqual(response.status_code, 403)

    def test_profile_write_requires_csrf(self):
        self.assertEqual(self.login(self.token()).status_code, 200)
        path = '/api/platform/developer/profile/'
        self.assertEqual(self.client.patch(path, {'first_name': 'Updated'}, content_type='application/json').status_code, 403)
        self.assertEqual(self.client.patch(path, {'first_name': 'Updated'}, content_type='application/json',
                                           HTTP_X_CSRFTOKEN=self.token()).status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Updated')

    def test_developer_cannot_access_admin_portal(self):
        self.assertEqual(self.login(self.token()).status_code, 200)
        self.assertEqual(self.client.get('/api/platform/admin/dashboard/').status_code, 403)
        self.assertEqual(self.client.get('/admin/').status_code, 302)

    def test_staff_flag_does_not_grant_platform_admin(self):
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        self.assertEqual(self.login(self.token()).status_code, 200)
        self.assertEqual(self.client.get('/api/platform/admin/dashboard/').status_code, 403)

    def test_sensitive_models_not_registered_in_default_admin(self):
        self.assertFalse(admin.site.is_registered(PlatformRoleAssignment))
        self.assertFalse(admin.site.is_registered(get_user_model()))
