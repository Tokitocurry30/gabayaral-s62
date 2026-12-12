from .grade_service import sync_quiz_grade
from django.db import transaction

from django.utils import timezone

from .models import (
    QuizAttempt,
    QuizQuestion,
    QuizAnswer,
)


# ==========================================
# SERIALIZE QUIZ QUESTIONS FOR STUDENTS
# ==========================================

def serialize_student_questions(version):

    questions = []

    for question in version.questions.prefetch_related(
        "options"
    ).all():

        questions.append({
            "id": question.pk,
            "question_text": question.question_text,
            "question_type": question.question_type,
            "points": question.points,
            "position": question.position,

            "options": [
                {
                    "id": option.pk,
                    "text": option.option_text,
                    "position": option.position,
                }
                for option in question.options.all()
            ],
        })

    return questions


# ==========================================
# SERIALIZE QUIZ ATTEMPT
# ==========================================

def serialize_attempt(
    attempt,
    teacher_view=False,
    include_questions=False,
):

    now = timezone.now()

    remaining_seconds = max(
        0,
        int(
            (attempt.expires_at - now).total_seconds()
        ),
    )

    status = attempt.status

    if (
        status == QuizAttempt.Status.IN_PROGRESS
        and now >= attempt.expires_at
    ):
        status = QuizAttempt.Status.EXPIRED

    grade_visible = (
        teacher_view
        or (attempt.status == QuizAttempt.Status.SUBMITTED
            and attempt.grade_released_at is not None and attempt.grade_released_at <= now)
    )

    feedback_visible = (
        teacher_view
        or (attempt.status == QuizAttempt.Status.SUBMITTED
            and attempt.feedback_released_at is not None and attempt.feedback_released_at <= now)
    )

    data = {
        "attempt_id": attempt.pk,
        "quiz_id": attempt.version.quiz_id,
        "version_id": attempt.version_id,
        "enrollment_id": attempt.enrollment_id,
        "title": attempt.version.title,
        "attempt_number": attempt.attempt_number,
        "status": status,

        "server_time": now.isoformat(),
        "can_resume": status == QuizAttempt.Status.IN_PROGRESS,
        "started_at": attempt.started_at.isoformat(),
        "expires_at": attempt.expires_at.isoformat(),

        "submitted_at": (
            attempt.submitted_at.isoformat()
            if attempt.submitted_at
            else None
        ),

        "remaining_seconds": (
            remaining_seconds
            if status == QuizAttempt.Status.IN_PROGRESS
            else 0
        ),

        "max_score": attempt.max_score,

        "score": (
            attempt.score
            if grade_visible
            else None
        ),

        "grade_released": (
            attempt.grade_released_at is not None
        ),

        "feedback_released": (
            attempt.feedback_released_at is not None
        ),

        "feedback": (
            attempt.feedback
            if feedback_visible
            else None
        ),
    }

    if not teacher_view:
        offering = attempt.version.quiz.subject_offering
        data.update({
            "subject_offering_id": offering.pk,
            "subject": offering.subject.name,
            "section": offering.section.name,
            "grade_level": offering.section.grade_level.name,
            "grade_released": grade_visible,
            "feedback_released": feedback_visible,
            "grade_released_at": attempt.grade_released_at.isoformat() if grade_visible and attempt.grade_released_at else None,
            "feedback_released_at": attempt.feedback_released_at.isoformat() if feedback_visible and attempt.feedback_released_at else None,
        })

    if (
        include_questions
        and status == QuizAttempt.Status.IN_PROGRESS
    ):

        data["questions"] = serialize_student_questions(
            attempt.version
        )

    if include_questions and status == QuizAttempt.Status.IN_PROGRESS:
        data["saved_answers"] = [{"question_id": a.question_id, "answer_value": a.answer_value, "selected_option_ids": [o.option_id for o in a.selected_options.all()], "saved_at": a.saved_at.isoformat()} for a in attempt.answers.filter(question__version_id=attempt.version_id).prefetch_related("selected_options")]

    return data


# ==========================================
# AUTOMATIC QUESTION SCORING
# ==========================================

def score_question(question, selected_option_ids):

    if (
        question.question_type
        == QuizQuestion.QuestionType.SHORT_ANSWER
    ):
        return None

    correct_ids = {
        option.pk
        for option in question.options.all()
        if option.is_correct
    }

    selected_ids = set(selected_option_ids)

    if selected_ids and selected_ids == correct_ids:
        return question.points

    return 0


# ==========================================
# RECALCULATE FINAL QUIZ SCORE
# ==========================================

def recalculate_attempt_score(attempt):

    answers = list(
        attempt.answers.filter(question__version_id=attempt.version_id)
    )

    expected_questions = (
        attempt.version.questions.count()
    )

    if attempt.answers.exclude(question__version_id=attempt.version_id).exists() or len(answers) != expected_questions:

        attempt.score = None

    elif any(
        answer.awarded_points is None
        for answer in answers
    ):

        # Manual grading is still required.

        attempt.score = None

    else:

        attempt.score = sum(
            answer.awarded_points
            for answer in answers
        )

    attempt.save(
        update_fields=["score"]
    )

    sync_quiz_grade(attempt)
    return attempt.score

@transaction.atomic
def finalize_expired_attempt(attempt_id):
    attempt = QuizAttempt.objects.select_for_update().get(pk=attempt_id)
    if attempt.status != QuizAttempt.Status.IN_PROGRESS or timezone.now() < attempt.expires_at:
        return attempt
    for question in attempt.version.questions.prefetch_related("options"):
        answer, _ = QuizAnswer.objects.get_or_create(attempt=attempt, question=question, defaults={"answer_value": "", "saved_at": timezone.now()})
        selected = [item.option_id for item in answer.selected_options.all()]
        if question.question_type == QuizQuestion.QuestionType.SHORT_ANSWER:
            points = None if answer.answer_value.strip() else 0
        else:
            points = score_question(question, selected) if selected else 0
        answer.awarded_points = points
        answer.save(update_fields=["awarded_points"])
    attempt.status = QuizAttempt.Status.SUBMITTED
    attempt.submitted_at = timezone.now()
    attempt.save(update_fields=["status", "submitted_at"])
    recalculate_attempt_score(attempt)
    return attempt
