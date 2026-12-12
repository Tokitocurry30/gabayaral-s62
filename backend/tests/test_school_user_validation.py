"""Validate the current teacher invitation endpoint, not the retired generic invitation draft."""
from unittest.mock import Mock, patch
from django.test import RequestFactory, SimpleTestCase
from schools.invitation_views import teacher_invitations


class SchoolUserValidationTests(SimpleTestCase):
    def post(self, data):
        request = RequestFactory().post("/api/auth/school-admin/teacher-invitations/", data=data, content_type="application/json")
        # These unit tests isolate payload validation; CSRF is tested separately.
        request._dont_enforce_csrf_checks = True
        with patch("schools.invitation_views.get_role_membership", return_value=(Mock(school_id=1), None)):
            return teacher_invitations(request)

    def test_invalid_email_is_rejected(self):
        self.assertEqual(self.post({"email": "invalid-email", "subject_offering_ids": [1]}).status_code, 400)

    def test_missing_email_is_rejected(self):
        self.assertEqual(self.post({"subject_offering_ids": [1]}).status_code, 400)

    def test_missing_offerings_is_rejected(self):
        self.assertEqual(self.post({"email": "teacher@example.com"}).status_code, 400)

    def test_invalid_offerings_are_rejected(self):
        for ids in ([], [True], [0], ["1"]):
            with self.subTest(ids=ids):
                self.assertEqual(self.post({"email": "teacher@example.com", "subject_offering_ids": ids}).status_code, 400)

    def test_invalid_request_data_is_rejected(self):
        self.assertEqual(self.post("{invalid json").status_code, 400)
