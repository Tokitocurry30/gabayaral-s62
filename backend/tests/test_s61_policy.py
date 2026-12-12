from django.conf import settings
from django.contrib.auth.password_validation import get_default_password_validators, validate_password
from django.core.exceptions import ValidationError
from django.test import TestCase


class S61PolicyTests(TestCase):
    def test_password_policy(self):
        validators = get_default_password_validators()
        self.assertEqual({type(v).__name__ for v in validators}, {
            "UserAttributeSimilarityValidator", "MinimumLengthValidator",
            "CommonPasswordValidator", "NumericPasswordValidator"})
        with self.assertRaises(ValidationError) as error:
            validate_password("X9!rT7#vQ2z")
        self.assertIn("password_too_short", [e.code for e in error.exception.error_list])
        validate_password("X9!rT7#vQ2zM")

    def test_session_policy(self):
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)
        self.assertEqual(settings.SESSION_COOKIE_AGE, 1209600)
        self.assertFalse(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")

    def test_registration_rejects_extra_fields(self):
        for key in ("password", "confirm_password", "role", "is_superuser", "school_id", "terms", "unexpected"):
            with self.subTest(key=key):
                payload = {"first_name": "Test", "last_name": "Person", "email": f"s61-{key}@example.invalid", key: "x"}
                response = self.client.post("/api/auth/register/", payload, content_type="application/json")
                self.assertEqual(response.status_code, 400)

    def test_registration_rejects_missing_fields(self):
        response = self.client.post("/api/auth/register/", {"first_name": "Test"}, content_type="application/json")
        self.assertEqual(response.status_code, 400)
