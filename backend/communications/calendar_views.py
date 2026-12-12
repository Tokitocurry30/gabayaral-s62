from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import F, OuterRef, Subquery
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache

from academics.enrollment_views import active_student_enrollments, get_role_membership
from schools.models import SchoolRoleAssignment
from assessments.models import ActivityVersion, QuizVersion, Quiz, RevisionRequest
from .personal_calendar_views import personal_events_in_range, serialize_personal_event


@require_GET
@never_cache
def student_academic_calendar(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error
    # Explicit local calendar dates; end date is inclusive.
    tz = ZoneInfo('Asia/Manila')
    now = timezone.now()
    today = now.astimezone(tz).date()
    try:
        start = date.fromisoformat(request.GET.get('start', today.replace(day=1).isoformat()))
        default_end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        end = date.fromisoformat(request.GET.get('end', default_end.isoformat()))
        if not 0 <= (end - start).days <= 92:
            raise ValueError
        lower = datetime.combine(start, time.min, tzinfo=tz)
        upper = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz)
        offering = request.GET.get('subject_offering_id')
        if offering is not None:
            offering = int(offering)
            if not 1 <= offering <= 2147483647:
                raise ValueError
    except (ValueError, OverflowError):
        return JsonResponse({'error': 'Use valid start/end dates, a range of at most 93 days, and a positive offering ID.'}, status=400)
    enrollments = active_student_enrollments(membership.school_id).filter(section_enrollment__membership=membership)
    if offering is not None:
        enrollments = enrollments.filter(subject_offering_id=offering)
    offerings = enrollments.values('subject_offering_id')
    events = []

    def add(kind, source, title, when, subject, **refs):
        if lower <= when < upper:
            events.append({'id': f'{kind}:{source}', 'type': kind, 'title': title,
                           'starts_at': when.isoformat(), 'subject_offering_id': subject.pk,
                           'subject': subject.subject.name, 'section': subject.section.name,
                           **refs})

    latest_activity = ActivityVersion.objects.filter(activity_id=OuterRef('activity_id'), published_at__lte=now).order_by('-version_number', '-pk').values('pk')[:1]
    activities = ActivityVersion.objects.filter(pk=Subquery(latest_activity), activity__is_active=True,
        activity__author__school_id=membership.school_id, activity__subject_offering_id__in=offerings,
        due_at__gte=lower, due_at__lt=upper).select_related('activity__subject_offering__subject', 'activity__subject_offering__section')
    for version in activities:
        add('ACTIVITY_DEADLINE', version.pk, version.title, version.due_at, version.activity.subject_offering,
            activity_id=version.activity_id, activity_version_id=version.pk, category=version.category)

    latest_quiz = QuizVersion.objects.filter(quiz_id=OuterRef('quiz_id'), published_at__lte=now).order_by('-version_number', '-pk').values('pk')[:1]
    quizzes = QuizVersion.objects.filter(pk=Subquery(latest_quiz), quiz__status=Quiz.Status.PUBLISHED,
        quiz__author__school_id=membership.school_id, quiz__subject_offering_id__in=offerings,
        available_from__lt=upper, available_until__gte=lower).select_related('quiz__subject_offering__subject', 'quiz__subject_offering__section')
    for version in quizzes:
        for kind, when in [('QUIZ_OPEN', version.available_from), ('QUIZ_CLOSE', version.available_until)]:
            add(kind, version.pk, version.title, when, version.quiz.subject_offering,
                quiz_id=version.quiz_id, quiz_version_id=version.pk)

    revisions = RevisionRequest.objects.filter(submission__enrollment_id__in=enrollments.values('pk'),
        submission__activity__subject_offering_id=F('submission__enrollment__subject_offering_id'),
        submission__activity__author__school_id=membership.school_id,
        submission__activity__is_active=True, requested_by__school_id=membership.school_id,
        reviewed_version__submission_id=F('submission_id'),
        reviewed_version__activity_version__activity_id=F('submission__activity_id'),
        reviewed_version__activity_version__published_at__lte=now,
        response_version__isnull=True, due_at__gte=lower, due_at__lt=upper).select_related(
        'submission__activity__subject_offering__subject', 'submission__activity__subject_offering__section',
        'reviewed_version__activity_version')
    for revision in revisions:
        add('REVISION_DEADLINE', revision.pk, revision.reviewed_version.activity_version.title,
            revision.due_at, revision.submission.activity.subject_offering,
            revision_id=revision.pk, submission_id=revision.submission_id,
            activity_id=revision.submission.activity_id)
    # Subject-filtered feeds contain academic records only.
    if offering is None:
        events.extend(serialize_personal_event(event) for event in personal_events_in_range(membership, lower, upper))
    events.sort(key=lambda item: (datetime.fromisoformat(item['starts_at']), item['id']))
    response = JsonResponse({'school_id': membership.school_id, 'start': start.isoformat(), 'end': end.isoformat(),
                             'timezone': 'Asia/Manila', 'total': len(events), 'events': events})
    response['Cache-Control'] = 'private, no-store'
    return response
