from django.test import SimpleTestCase
from .preference_views import validate_preferences, serialize_preferences


class PreferenceValidationTests(SimpleTestCase):
    def test_defaults(self):
        self.assertEqual(serialize_preferences()['preferences']['text_size'], 100)

    def test_valid_partial_update(self):
        self.assertEqual(validate_preferences({'preferred_language': 'fil'}), {'preferred_language': 'fil'})

    def test_reject_invalid_values(self):
        for data in ({'user_id': 2}, {'text_size': True}, {'text_size': 201},
                     {'preferred_language': []}, {'read_aloud_enabled': 'false'},
                     {'speech_rate': float('nan')}, {'speech_rate': 2.1}, {'speech_rate': 1.001}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate_preferences(data)
