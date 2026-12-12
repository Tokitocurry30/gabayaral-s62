from types import SimpleNamespace
from unittest.mock import Mock
from django.test import SimpleTestCase
from assessments.models import QuizQuestion
from assessments.quiz_attempt_service import score_question, serialize_student_questions


class QuizSecurityTests(SimpleTestCase):
    def question(self):
        options = Mock()
        options.all.return_value = [SimpleNamespace(pk=1, option_text="A", position=1, is_correct=True), SimpleNamespace(pk=2, option_text="B", position=2, is_correct=False)]
        return SimpleNamespace(pk=1, question_text="Example", question_type=QuizQuestion.QuestionType.MULTIPLE_CHOICE, points=2, position=1, options=options)

    def test_student_questions_hide_answer_keys(self):
        version = Mock()
        version.questions.prefetch_related.return_value.all.return_value = [self.question()]
        for option in serialize_student_questions(version)[0]["options"]:
            self.assertNotIn("is_correct", option)

    def test_objective_scoring(self):
        q = self.question()
        self.assertEqual(score_question(q, [1]), 2)
        self.assertEqual(score_question(q, [2]), 0)
        self.assertEqual(score_question(q, []), 0)

    def test_empty_answer_never_scores_on_malformed_key(self):
        q = self.question()
        q.options.all.return_value = []
        self.assertEqual(score_question(q, []), 0)
