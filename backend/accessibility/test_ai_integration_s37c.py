from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from .views import activity_instructions


class ActivityInstructionTests(SimpleTestCase):
    def test_missing_activity(self):
        self.assertIsNone(activity_instructions(None))

    @patch("accessibility.views.ActivityVersion.objects.filter")
    def test_exact_latest_version(self, query):
        version = Mock(pk=3, instructions="Read chapter one")
        query.return_value.order_by.return_value.first.return_value = version
        self.assertEqual(activity_instructions(Mock(), 3), "Read chapter one")
        self.assertIsNone(activity_instructions(Mock(), 2))

    @patch("accessibility.views.ActivityVersion.objects.filter")
    def test_no_published_version(self, query):
        query.return_value.order_by.return_value.first.return_value = None
        self.assertIsNone(activity_instructions(Mock()))
