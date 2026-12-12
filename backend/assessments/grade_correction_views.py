from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from accounts.views import read_json
from academics.enrollment_views import get_role_membership
from schools.models import SchoolRoleAssignment
from .grade_review_views import scoped_grades
from .grade_service import snapshot
from .models import ActivitySubmission, ActivityGrade, QuizAttempt, QuizAnswer, QuizQuestion, GradeRecord, GradeRecordHistory


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


@never_cache
@require_GET
def teacher_grade_history(request, grade_id):
    membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if denied is not None:
        return denied
    record = scoped_grades(membership, True).filter(pk=grade_id).first()
    if record is None:
        return error('Grade not found.', 404)
    return JsonResponse({'grade_record_id': record.pk, 'current': snapshot(record), 'history': [
        {'id': h.pk, 'previous_state': h.previous_state, 'new_state': h.new_state,
         'reason': h.reason, 'changed_by_id': h.changed_by_id, 'created_at': h.created_at.isoformat()}
        for h in record.history.all()]})


@never_cache
@csrf_protect
@require_POST
def correct_grade(request, grade_id):
    membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if denied is not None:
        return denied
    data = read_json(request)
    allowed = {'reason', 'score', 'feedback', 'answer_points', 'withhold_grade', 'withhold_feedback'}
    if not isinstance(data, dict) or set(data) - allowed:
        return error('Invalid correction fields.')
    reason = data.get('reason')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 4000:
        return error('Correction reason required (1–4000 characters).')
    for key in ('withhold_grade', 'withhold_feedback'):
        if key in data and type(data[key]) is not bool:
            return error('Withhold settings must be boolean.')
    if 'feedback' in data and (not isinstance(data['feedback'], str) or len(data['feedback']) > 20000):
        return error('Invalid feedback.')
    if 'score' in data and (type(data['score']) is not int or data['score'] < 0):
        return error('Invalid score.')
    try:
        with transaction.atomic():
            return _correct(membership, grade_id, data, reason.strip())
    except ValidationError:
        return error('Grade consistency validation failed.', 409)


def _correct(membership, grade_id, data, reason):
    # Match existing grading/release lock order: source first, canonical record second.
    candidate = scoped_grades(membership, True).filter(pk=grade_id).first()
    if candidate is None:
        return error('Grade not found.', 404)
    if candidate.activity_submission_id:
        source = ActivitySubmission.objects.select_for_update().get(pk=candidate.activity_submission_id)
    else:
        source = QuizAttempt.objects.select_for_update().get(pk=candidate.quiz_attempt_id)
    record = scoped_grades(membership, True).select_for_update(of=('self',)).filter(pk=grade_id).first()
    if record is None or (record.activity_submission_id, record.quiz_attempt_id) != (candidate.activity_submission_id, candidate.quiz_attempt_id):
        return error('Grade not found.', 404)
    before = snapshot(record)
    changes = []
    if record.activity_submission_id:
        if 'answer_points' in data:
            return error('Activity corrections use score.')
        legacy = ActivityGrade.objects.select_for_update().filter(submission=source, enrollment_id=record.enrollment_id).first()
        if legacy is None or legacy.score != record.score or legacy.feedback != record.feedback:
            return error('Activity grade synchronization conflict.', 409)
        new_score = data.get('score', record.score)
    else:
        if 'score' in data:
            return error('Quiz corrections use answer_points, not total score.')
        if (source.score, source.max_score, source.feedback, source.grade_released_at, source.feedback_released_at) != (record.score, record.max_score, record.feedback, record.grade_released_at, record.feedback_released_at):
            return error('Quiz grade synchronization conflict.', 409)
        answers = list(QuizAnswer.objects.select_for_update(of=('self',)).filter(attempt=source).select_related('question'))
        if (len(answers) != source.version.questions.count() or any(a.question.version_id != source.version_id or a.awarded_points is None or a.awarded_points > a.question.points for a in answers) or sum(a.awarded_points for a in answers) != record.score):
            return error('Quiz answer consistency conflict.', 409)
        by_id = {a.pk: a for a in answers}
        requested = data.get('answer_points', [])
        if not isinstance(requested, list) or len(requested) > len(answers):
            return error('Invalid answer corrections.')
        seen = set()
        for item in requested:
            if not isinstance(item, dict) or set(item) != {'answer_id', 'awarded_points'}:
                return error('Invalid answer correction.')
            aid, points = item['answer_id'], item['awarded_points']
            if type(aid) is not int or aid in seen or aid not in by_id or type(points) is not int:
                return error('Invalid or duplicate answer ID or points.')
            seen.add(aid)
            a = by_id[aid]
            if a.question.question_type != QuizQuestion.QuestionType.SHORT_ANSWER or not 0 <= points <= a.question.points:
                return error('Only short-answer points within the question maximum may be corrected.')
            if points != a.awarded_points:
                changes.append((a, a.awarded_points, points))
        new_score = record.score + sum(new - old for _, old, new in changes)
    if not 0 <= new_score <= record.max_score:
        return error('Score exceeds assessment range.')
    new_feedback = data.get('feedback', record.feedback)
    if (new_score != record.score or changes) and record.grade_released_at and not data.get('withhold_grade'):
        return error('Explicitly withhold the released grade before correcting it.', 409)
    if new_feedback != record.feedback and record.feedback_released_at and not data.get('withhold_feedback'):
        return error('Explicitly withhold released feedback before correcting it.', 409)
    record.score, record.feedback = new_score, new_feedback
    if data.get('withhold_grade'):
        record.grade_released_at = None
    if data.get('withhold_feedback'):
        record.feedback_released_at = None
    if snapshot(record) == before and not changes:
        return error('No changes requested.')
    record.graded_by = membership
    record.full_clean()
    if record.activity_submission_id:
        legacy.score, legacy.feedback, legacy.graded_by = new_score, new_feedback, membership
        legacy.save(update_fields=['score', 'feedback', 'graded_by', 'graded_at'])
    else:
        for answer, _, new in changes:
            answer.awarded_points = new
            answer.save(update_fields=['awarded_points'])
        source.score, source.feedback = new_score, new_feedback
        source.grade_released_at = record.grade_released_at
        source.feedback_released_at = record.feedback_released_at
        source.save(update_fields=['score', 'feedback', 'grade_released_at', 'feedback_released_at'])
    record.save()
    after = snapshot(record)
    if changes:
        before['answer_points'] = [{'answer_id': a.pk, 'awarded_points': old} for a, old, _ in changes]
        after['answer_points'] = [{'answer_id': a.pk, 'awarded_points': new} for a, _, new in changes]
    history = GradeRecordHistory.objects.create(grade_record=record, changed_by=membership, previous_state=before, new_state=after, reason=reason)
    return JsonResponse({'grade_record_id': record.pk, 'history_id': history.pk, **snapshot(record)})
