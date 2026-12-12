from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache
from academics.enrollment_views import get_role_membership, active_student_enrollments
from schools.models import SchoolRoleAssignment
from .models import GradeRecord, QuizAttempt


def serialize_student_grade(record, now):
    grade_visible = bool(record.grade_released_at and record.grade_released_at <= now)
    feedback_visible = bool(record.feedback_released_at and record.feedback_released_at <= now)
    offering = record.enrollment.subject_offering
    activity = record.activity_submission
    attempt = record.quiz_attempt
    return {
        'grade_record_id': record.pk,
        'enrollment_id': record.enrollment_id,
        'subject_offering_id': offering.pk,
        'subject': offering.subject.name,
        'section': offering.section.name,
        'assessment_type': 'ACTIVITY' if activity else 'QUIZ',
        'assessment_id': activity.activity_id if activity else attempt.version.quiz_id,
        'title': activity.activity.title if activity else attempt.version.title,
        'submission_id': activity.pk if activity else None,
        'attempt_id': attempt.pk if attempt else None,
        'attempt_number': attempt.attempt_number if attempt else None,
        'score': record.score if grade_visible else None,
        'max_score': record.max_score,
        'feedback': record.feedback if feedback_visible else None,
        'grade_released': grade_visible,
        'feedback_released': feedback_visible,
        'grade_released_at': record.grade_released_at.isoformat() if grade_visible else None,
        'feedback_released_at': record.feedback_released_at.isoformat() if feedback_visible else None,
    }


def scoped_student_grades(membership):
    enrollments = active_student_enrollments(membership.school_id).filter(section_enrollment__membership=membership)
    records = GradeRecord.objects.filter(enrollment__in=enrollments).filter(
        Q(activity_submission__isnull=False, quiz_attempt__isnull=True,
          activity_submission__enrollment_id=F('enrollment_id'),
          activity_submission__activity__subject_offering_id=F('enrollment__subject_offering_id'),
          activity_submission__activity__author__school_id=membership.school_id)
        | Q(activity_submission__isnull=True, quiz_attempt__isnull=False,
            quiz_attempt__enrollment_id=F('enrollment_id'),
            quiz_attempt__version__quiz__subject_offering_id=F('enrollment__subject_offering_id'),
            quiz_attempt__version__quiz__author__school_id=membership.school_id,
            quiz_attempt__status=QuizAttempt.Status.SUBMITTED)
    ).filter(Q(graded_by__isnull=True) | Q(graded_by__school_id=membership.school_id))
    return records


@never_cache
@require_GET
def student_my_grades(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error
    kind = request.GET.get('assessment_type', 'ALL').upper()
    if kind not in ('ALL', 'ACTIVITY', 'QUIZ'):
        return JsonResponse({'error': 'Invalid assessment_type.'}, status=400)
    offering_id = request.GET.get('subject_offering_id')
    if offering_id is not None:
        if not offering_id.isascii() or not offering_id.isdecimal() or len(offering_id) > 19 or not 0 < int(offering_id) <= 9223372036854775807:
            return JsonResponse({'error': 'Invalid subject_offering_id.'}, status=400)
    records = scoped_student_grades(membership)
    if offering_id is not None:
        records = records.filter(enrollment__subject_offering_id=int(offering_id))
    if kind == 'ACTIVITY':
        records = records.filter(activity_submission__isnull=False)
    elif kind == 'QUIZ':
        records = records.filter(quiz_attempt__isnull=False)
    now = timezone.now()
    # Do not reveal even the existence of a fully withheld grade record.
    records = records.filter(Q(grade_released_at__lte=now) | Q(feedback_released_at__lte=now))
    records = records.select_related('enrollment__subject_offering__subject', 'enrollment__subject_offering__section', 'activity_submission__activity', 'quiz_attempt__version').order_by('-created_at', '-pk')
    grades = [serialize_student_grade(record, now) for record in records]
    return JsonResponse({'school_id': membership.school_id, 'total': len(grades), 'grades': grades})


@never_cache
@require_GET
def student_grade_changes(request, grade_id):
    from django.utils.dateparse import parse_datetime

    membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if denied is not None:
        return denied
    now = timezone.now()
    record = scoped_student_grades(membership).filter(pk=grade_id).filter(
        Q(grade_released_at__lte=now) | Q(feedback_released_at__lte=now)
    ).first()
    if record is None:
        return JsonResponse({"error": "Released grade not found."}, status=404)

    # A snapshot can be published only during its own lifetime. In particular,
    # values edited repeatedly while withheld must never enter this timeline.
    history = list(record.history.order_by("created_at", "pk").values("created_at", "new_state"))
    changes = []
    for field, release_field in (("score", "grade_released_at"), ("feedback", "feedback_released_at")):
        current_release = getattr(record, release_field)
        if not current_release or current_release > now:
            continue
        previous = None
        seen = False
        for index, entry in enumerate(history):
            state = entry["new_state"]
            raw = state.get(release_field)
            if not raw or field not in state:
                continue
            release = parse_datetime(raw)
            if release is None or timezone.is_naive(release):
                continue
            visible_from = max(release, entry["created_at"])
            next_change = history[index + 1]["created_at"] if index + 1 < len(history) else None
            if visible_from > now or (next_change and visible_from >= next_change):
                continue
            value = state[field]
            if seen and previous != value:
                changes.append({"field": field, "previous": previous, "value": value,
                                "released_at": visible_from.isoformat()})
            previous, seen = value, True
    changes.sort(key=lambda change: change["released_at"], reverse=True)
    return JsonResponse({"changes": changes})
