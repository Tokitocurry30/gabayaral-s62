import json
from unittest.mock import Mock, patch

from django.test import Client, TestCase
from django.urls import reverse


class LoginAPITests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.url = reverse("accounts:login")
        self.token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]

    def post(self, data):
        return self.client.post(self.url, data=data,
                                content_type="application/json",
                                HTTP_X_CSRFTOKEN=self.token)

    def test_login_route_exists(self):
        self.assertEqual(self.url, "/api/auth/login/")

    def test_invalid_json_is_rejected(self):
        self.assertEqual(self.post("{invalid json").status_code, 400)

    def test_missing_credentials_are_rejected(self):
        self.assertEqual(self.post({"email": ""}).status_code, 400)

    @patch("accounts.views.authenticate", return_value=None)
    def test_invalid_credentials_are_rejected(self, mock_auth):
        response = self.post({"email": "student1@example.com", "password": "wrongpassword"})
        self.assertEqual(response.status_code, 401)
        mock_auth.assert_called_once()

    @patch("accounts.views.login")
    @patch("accounts.views.authenticate")
    def test_successful_login(self, mock_auth, mock_login):
        mock_auth.return_value = Mock(pk=1, email="student1@example.com", first_name="Juan", last_name="Dela Cruz")
        response = self.post({"email": " STUDENT1@EXAMPLE.COM ", "password": "correctpassword"})
        self.assertEqual(response.status_code, 200)
        mock_login.assert_called_once()
        self.assertEqual(mock_auth.call_args.kwargs["email"], "student1@example.com")
        self.assertEqual(response.json()["user"]["email"], "student1@example.com")

    def test_get_method_is_rejected(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_missing_csrf_is_rejected(self):
        response = self.client.post(self.url, {"email": "student1@example.com", "password": "test"}, content_type="application/json")
        self.assertEqual(response.status_code, 403)
