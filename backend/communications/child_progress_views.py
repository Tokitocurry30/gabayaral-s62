from collections import defaultdict

from django.db.models import F, OuterRef, Subquery
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from academics.models import TeacherAssignment
from schools.models import SchoolMembership, SchoolRoleAssignment
from assessments.models import ActivityVersion, ActivitySubmission, QuizAttempt
from assessments.student_grade_views import scoped_student_grades
from .parent_views import authorize_parent_link, child_enrollments


@never_cache
@require_GET
def parent_child_offerings(request, link_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    now = timezone.now()
    school_id = link.guardian.school_id
    enrollments = child_enrollments(link)
    rows = list(enrollments.select_related(
        'subject_offering__subject', 'subject_offering__section__grade_level',
    ).order_by('subject_offering__subject__name', 'pk'))
    offering_ids = [e.subject_offering_id for e in rows]
    teachers = defaultdict(list)
    for assignment in TeacherAssignment.objects.filter(
        subject_offering_id__in=offering_ids, is_active=True,
        membership__school_id=school_id,
        membership__status=SchoolMembership.Status.ACTIVE,
        membership__user__is_active=True,
        membership__role_assignments__role=SchoolRoleAssignment.Role.TEACHER,
        membership__role_assignments__is_active=True,
    ).select_related('membership__user').distinct():
        teachers[assignment.subject_offering_id].append({
            'name': assignment.membership.user.get_full_name(),
        })
    latest = ActivityVersion.objects.filter(
        activity_id=OuterRef('activity_id'), published_at__lte=now,
    ).order_by('-version_number', '-pk').values('pk')[:1]
    versions = ActivityVersion.objects.filter(
        pk=Subquery(latest), activity__is_active=True,
        activity__author__school_id=school_id,
        activity__subject_offering_id__in=offering_ids,
    ).values('activity_id', 'activity__subject_offering_id', 'due_at')
    submissions = set(ActivitySubmission.objects.filter(
        enrollment__in=enrollments,
        enrollment__subject_offering_id=F('activity__subject_offering_id'),
        activity__author__school_id=school_id,
    ).values_list('enrollment_id', 'activity_id'))
    activities = defaultdict(list)
    for version in versions:
        activities[version['activity__subject_offering_id']].append(version)
    attempts = defaultdict(int)
    for enrollment_id in QuizAttempt.objects.filter(
        enrollment__in=enrollments, status=QuizAttempt.Status.SUBMITTED,
        version__published_at__lte=now,
        version__quiz__author__school_id=school_id,
        version__quiz__subject_offering_id=F('enrollment__subject_offering_id'),
    ).values_list('enrollment_id', flat=True):
        attempts[enrollment_id] += 1
    released = defaultdict(int)
    for enrollment_id in scoped_student_grades(link.section_enrollment.membership).filter(
        enrollment__in=enrollments, grade_released_at__lte=now,
        score__isnull=False,
    ).values_list('enrollment_id', flat=True):
        released[enrollment_id] += 1
    result = []
    for enrollment in rows:
        offering = enrollment.subject_offering
        assigned = teachers[offering.pk]
        counts = {'submitted_activities': 0, 'pending_activities': 0, 'overdue_activities': 0}
        for version in activities[offering.pk]:
            if (enrollment.pk, version['activity_id']) in submissions:
                counts['submitted_activities'] += 1
            elif now >= version['due_at']:
                counts['overdue_activities'] += 1
            else:
                counts['pending_activities'] += 1
        result.append({
            'subject_offering_id': offering.pk,
            'subject': offering.subject.name,
            'subject_code': offering.subject.code,
            'section': offering.section.name,
            'grade_level': offering.section.grade_level.name,
            'teacher': assigned[0] if len(assigned) == 1 else None,
            'teacher_status': 'ASSIGNED' if len(assigned) == 1 else 'UNASSIGNED' if not assigned else 'ASSIGNMENT_CONFLICT',
            'progress': {**counts, 'total_activities': sum(counts.values()),
                         'submitted_quiz_attempts': attempts[enrollment.pk],
                         'released_grade_count': released[enrollment.pk]},
        })
    student = link.section_enrollment.membership.user
    return JsonResponse({'guardian_link_id': link.pk, 'school_id': school_id,
                         'student': {'id': student.pk, 'name': student.get_full_name()},
                         'total': len(result), 'offerings': result})
