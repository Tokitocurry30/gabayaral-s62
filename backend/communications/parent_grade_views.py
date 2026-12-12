from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from assessments.student_grade_views import scoped_student_grades, serialize_student_grade
from .parent_views import authorize_parent_link, child_enrollments


@never_cache
@require_GET
def parent_child_grades(request, link_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    kind = request.GET.get('assessment_type', 'ALL').upper()
    if kind not in ('ALL', 'ACTIVITY', 'QUIZ'):
        return JsonResponse({'error': 'Invalid assessment_type.'}, status=400)
    offering_id = request.GET.get('subject_offering_id')
    enrollments = child_enrollments(link)
    if offering_id is not None:
        if (not offering_id.isascii() or not offering_id.isdecimal()
                or len(offering_id) > 19 or not 0 < int(offering_id) <= 9223372036854775807):
            return JsonResponse({'error': 'Invalid subject_offering_id.'}, status=400)
        enrollments = enrollments.filter(subject_offering_id=int(offering_id))
    now = timezone.now()
    records = scoped_student_grades(link.section_enrollment.membership).filter(
        enrollment__in=enrollments,
    ).filter(Q(grade_released_at__lte=now) | Q(feedback_released_at__lte=now))
    if kind == 'ACTIVITY':
        records = records.filter(activity_submission__isnull=False)
    elif kind == 'QUIZ':
        records = records.filter(quiz_attempt__isnull=False)
    records = records.select_related(
        'enrollment__subject_offering__subject', 'enrollment__subject_offering__section',
        'activity_submission__activity', 'quiz_attempt__version',
    ).order_by('-created_at', '-pk')
    grades = []
    for record in records:
        item = serialize_student_grade(record, now)
        # Parent response intentionally excludes internal submission and attempt identifiers.
        grades.append({key: item[key] for key in (
            'grade_record_id', 'subject_offering_id', 'subject', 'section',
            'assessment_type', 'title', 'attempt_number', 'score', 'max_score',
            'feedback', 'grade_released', 'feedback_released',
            'grade_released_at', 'feedback_released_at',
        )})
    return JsonResponse({'guardian_link_id': link.pk, 'school_id': link.guardian.school_id,
                         'total': len(grades), 'grades': grades})
