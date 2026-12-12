from django.db import transaction
from django.utils import timezone
from .models import GradeRecord, GradeRecordHistory, QuizAttempt


def snapshot(record):
    return {key: (value.isoformat() if hasattr(value, "isoformat") else value)
            for key in ("score", "max_score", "feedback", "graded_by_id", "grade_released_at", "feedback_released_at")
            for value in [getattr(record, key)]}


def persist(record, before, actor, reason):
    record.full_clean()
    after = snapshot(record)
    if before != after:
        record.save()
        GradeRecordHistory.objects.create(grade_record=record, changed_by=actor,
            previous_state=before, new_state=after, reason=reason)
    return record


@transaction.atomic
def sync_activity_grade(grade):
    submission = grade.submission
    version = submission.versions.first()
    maximum = version.activity_version.max_score if version else submission.activity.max_score
    record = GradeRecord.objects.select_for_update().filter(activity_submission=submission).first()
    if record is not None:
        return record
    record = GradeRecord(activity_submission=submission, enrollment=grade.enrollment,
        graded_by=grade.graded_by, score=grade.score, max_score=maximum, feedback=grade.feedback)
    return persist(record, {}, grade.graded_by, "Initial activity grade import")


@transaction.atomic
def sync_quiz_grade(attempt, actor=None):
    if attempt.status != QuizAttempt.Status.SUBMITTED or attempt.score is None:
        return None
    record = GradeRecord.objects.select_for_update().filter(quiz_attempt=attempt).first()
    before = snapshot(record) if record else {}
    if record is None:
        record = GradeRecord(quiz_attempt=attempt, enrollment=attempt.enrollment)
    record.score = attempt.score
    record.max_score = attempt.max_score
    record.feedback = attempt.feedback
    record.grade_released_at = attempt.grade_released_at
    record.feedback_released_at = attempt.feedback_released_at
    return persist(record, before, actor, "Quiz grade synchronization")


def activity_visibility(submission):
    record = GradeRecord.objects.filter(activity_submission=submission, enrollment_id=submission.enrollment_id).first()
    now = timezone.now()
    grade_visible = record and record.grade_released_at and record.grade_released_at <= now
    feedback_visible = record and record.feedback_released_at and record.feedback_released_at <= now
    return {"score": record.score if grade_visible else None,
            "feedback": record.feedback if feedback_visible else None,
            "status": "GRADED" if grade_visible else "SUBMITTED"}
