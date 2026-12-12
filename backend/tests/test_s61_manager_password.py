from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase


class S61ManagerPasswordTests(SimpleTestCase):
    def setUp(self):
        self.User = get_user_model()

    def test_short_password_rejected_before_save(self):
        with patch.object(self.User, "save") as save:
            with self.assertRaises(ValidationError):
                self.User.objects.create_user(email="fixture@example.invalid", password="Short!8z")
            save.assert_not_called()

    def test_numeric_password_rejected_before_save(self):
        with patch.object(self.User, "save") as save:
            with self.assertRaises(ValidationError):
                self.User.objects.create_user(email="fixture@example.invalid", password="1234567890123456")
            save.assert_not_called()

    def test_superuser_uses_same_policy(self):
        with patch.object(self.User, "save") as save:
            with self.assertRaises(ValidationError):
                self.User.objects.create_superuser(email="fixture@example.invalid", password="Short!8z")
            save.assert_not_called()

    def test_none_password_remains_unusable(self):
        with patch.object(self.User, "save") as save:
            user = self.User.objects.create_user(email="fixture@example.invalid", password=None)
            self.assertFalse(user.has_usable_password())
            save.assert_called_once()

    def test_valid_password_is_hashed(self):
        password = "Fixture-only!93zQ7m"
        with patch.object(self.User, "save") as save:
            user = self.User.objects.create_user(email="fixture@example.invalid", password=password)
            self.assertTrue(user.check_password(password))
            self.assertNotEqual(user.password, password)
            save.assert_called_once()
