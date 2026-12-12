"""
GabayAral Email Authentication Design Tests

These tests document the proposed email-based
authentication requirements.

No database migrations are required.
"""

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase


class EmailAuthenticationDesignTests(SimpleTestCase):

    def test_custom_user_model_exists(self):
        User = get_user_model()

        self.assertEqual(
            User._meta.label,
            "accounts.User"
        )

    def test_email_field_exists(self):
        User = get_user_model()

        field_names = [
            field.name
            for field in User._meta.fields
        ]

        self.assertIn("email", field_names)

    def test_email_is_login_identifier(self):
        """
        Proposed final requirement.

        Expected to fail until the approved
        email-based User model is implemented.
        """
        User = get_user_model()

        self.assertEqual(
            User.USERNAME_FIELD,
            "email"
        )