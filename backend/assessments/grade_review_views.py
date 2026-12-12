from communications.notification_service import notify_grade_review
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from accounts.views import read_json
from academics.enrollment_views import get_role_membership, active_student_enrollments
from communications.announcement_service import teacher_offerings
from schools.models import SchoolRoleAssignment
from .models import GradeRecord, GradeReviewRequest, QuizAttempt


def scoped_grades(membership, teacher=False):
    enrollments = active_student_enrollments(membership.school_id)
    if teacher:
        enrollments = enrollments.filter(subject_offering_id__in=teacher_offerings(membership))
    else:
        enrollments = enrollments.filter(section_enrollment__membership=membership)
    activity = Q(activity_submission__isnull=False, quiz_attempt__isnull=True,
                 activity_submission__enrollment_id=F('enrollment_id'),
                 activity_submission__activity__subject_offering_id=F('enrollment__subject_offering_id'),
                 activity_submission__activity__author__school_id=membership.school_id)
    quiz = Q(activity_submission__isnull=True, quiz_attempt__isnull=False,
             quiz_attempt__enrollment_id=F('enrollment_id'),
             quiz_attempt__version__quiz__subject_offering_id=F('enrollment__subject_offering_id'),
             quiz_attempt__version__quiz__author__school_id=membership.school_id,
             quiz_attempt__status=QuizAttempt.Status.SUBMITTED)
    if teacher:
        activity &= Q(activity_submission__activity__author=membership)
        quiz &= Q(quiz_attempt__version__quiz__author=membership)
    return GradeRecord.objects.filter(enrollment__in=enrollments).filter(activity | quiz).filter(Q(graded_by__isnull=True) | Q(graded_by__school_id=membership.school_id))


def serialize(case):
    return {'id': case.pk, 'grade_record_id': case.grade_record_id,
            'status': case.status, 'reason': case.reason, 'response': case.response,
            'created_at': case.created_at.isoformat(),
            'reviewed_at': case.reviewed_at.isoformat() if case.reviewed_at else None}


def list_cases(request, membership, teacher=False):
    cases = GradeReviewRequest.objects.filter(grade_record__in=scoped_grades(membership, teacher), requested_by_id=F('grade_record__enrollment__section_enrollment__membership_id'))
    if not teacher:
        cases = cases.filter(requested_by=membership)
    status = request.GET.get('status', 'ALL')
    if status not in ('ALL', 'PENDING', 'RESOLVED'):
        return JsonResponse({'error': 'Invalid status.'}, status=400)
    if status != 'ALL':
        cases = cases.filter(status=status)
    return JsonResponse({'reviews': [serialize(c) for c in cases]})


@never_cache
@csrf_protect
@require_http_methods(['GET', 'POST'])
def student_grade_reviews(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error
    if request.method == 'GET':
        return list_cases(request, membership)
    data = read_json(request)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid JSON.'}, status=400)
    grade_id, reason = data.get('grade_record_id'), data.get('reason')
    if type(grade_id) is not int or not 0 < grade_id <= 9223372036854775807 or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 4000:
        return JsonResponse({'error': 'Valid grade_record_id and reason required.'}, status=400)
    with transaction.atomic():
        grade = scoped_grades(membership).select_for_update(of=('self',)).filter(pk=grade_id, grade_released_at__lte=timezone.now()).first()
        if grade is None:
            return JsonResponse({'error': 'Released grade not found.'}, status=404)
        if GradeReviewRequest.objects.filter(grade_record=grade, status='PENDING').exists():
            return JsonResponse({'error': 'A pending review already exists.'}, status=409)
        case = GradeReviewRequest.objects.create(grade_record=grade, requested_by=membership, reason=reason.strip())
        notify_grade_review(case)
    return JsonResponse(serialize(case), status=201)


@never_cache
@require_http_methods(['GET'])
def teacher_grade_reviews(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if error is not None:
        return error
    return list_cases(request, membership, True)


@never_cache
@csrf_protect
@require_POST
def resolve_grade_review(request, review_id):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if error is not None:
        return error
    data = read_json(request)
    response = data.get('response') if isinstance(data, dict) else None
    if not isinstance(response, str) or not 1 <= len(response.strip()) <= 4000:
        return JsonResponse({'error': 'Valid response required.'}, status=400)
    with transaction.atomic():
        case = GradeReviewRequest.objects.select_for_update(of=('self',)).filter(pk=review_id, grade_record__in=scoped_grades(membership, True), requested_by_id=F('grade_record__enrollment__section_enrollment__membership_id')).first()
        if case is None:
            return JsonResponse({'error': 'Review not found.'}, status=404)
        if case.status != 'PENDING':
            return JsonResponse({'error': 'Review already resolved.'}, status=409)
        case.status = 'RESOLVED'
        case.response = response.strip()
        case.reviewed_by = membership
        case.reviewed_at = timezone.now()
        case.save(update_fields=['status', 'response', 'reviewed_by', 'reviewed_at'])
        notify_grade_review(case, resolved=True)
    return JsonResponse(serialize(case))

@never_cache
@require_GET
def teacher_grade_directory(request):
    from .student_grade_views import serialize_student_grade
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if error is not None:
        return error
    records = scoped_grades(membership, True).select_related(
        "enrollment__section_enrollment__membership__user", "enrollment__subject_offering__subject",
        "enrollment__subject_offering__section", "activity_submission__activity", "quiz_attempt__version")
    now = timezone.now()
    grades = []
    for record in records.order_by("-pk"):
        row = serialize_student_grade(record, now)
        student = record.enrollment.section_enrollment.membership.user
        row.update(score=record.score, feedback=record.feedback, student=student.get_full_name() or student.email)
        grades.append(row)
    return JsonResponse({"grades": grades})
