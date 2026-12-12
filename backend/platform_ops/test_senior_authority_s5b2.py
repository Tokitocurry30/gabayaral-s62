from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase
from django.http import JsonResponse
from .permissions import require_senior_platform_admin


class SeniorAuthorityTests(SimpleTestCase):
    @patch("platform_ops.permissions.require_platform_admin")
    def test_regular_admin_denied(self, guard):
        guard.return_value = (SimpleNamespace(is_senior=False), None)
        assignment, error = require_senior_platform_admin(None)
        self.assertIsNone(assignment)
        self.assertEqual(error.status_code, 403)

    @patch("platform_ops.permissions.require_platform_admin")
    def test_senior_admin_allowed(self, guard):
        record = SimpleNamespace(is_senior=True)
        guard.return_value = (record, None)
        self.assertEqual(require_senior_platform_admin(None), (record, None))

    @patch("platform_ops.permissions.require_platform_admin")
    def test_base_denial_preserved(self, guard):
        error = JsonResponse({"error": "Denied"}, status=403)
        guard.return_value = (None, error)
        self.assertEqual(require_senior_platform_admin(None), (None, error))
