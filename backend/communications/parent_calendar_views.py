from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import F, OuterRef, Subquery
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache

from .parent_views import authorize_parent_link, child_enrollments
from assessments.models import ActivitySubmission
from assessments.models import ActivityVersion, QuizVersion, Quiz, RevisionRequest


@require_GET
@never_cache
def parent_child_calendar(request, link_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    membership = link.guardian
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
    enrollments = child_enrollments(link)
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
            activity_id=revision.submission.activity_id)
    events.sort(key=lambda item: (datetime.fromisoformat(item['starts_at']), item['id']))
    response = JsonResponse({'guardian_link_id': link.pk, 'school_id': membership.school_id, 'start': start.isoformat(), 'end': end.isoformat(),
                             'timezone': 'Asia/Manila', 'total': len(events), 'events': events})
    response['Cache-Control'] = 'private, no-store'
    return response


@require_GET
@never_cache
def parent_child_activities(request, link_id):
    link, error = authorize_parent_link(request, link_id)
    if error is not None:
        return error
    now = timezone.now()
    enrollments = child_enrollments(link)
    status = request.GET.get('status', 'ALL').upper()
    if status not in ('ALL', 'SUBMITTED', 'PENDING', 'OVERDUE'):
        return JsonResponse({'error': 'Invalid status.'}, status=400)
    offering = request.GET.get('subject_offering_id')
    if offering is not None:
        try:
            offering = int(offering)
            if not 1 <= offering <= 2147483647:
                raise ValueError
        except ValueError:
            return JsonResponse({'error': 'Invalid offering ID.'}, status=400)
        enrollments = enrollments.filter(subject_offering_id=offering)
    latest = ActivityVersion.objects.filter(
        activity_id=OuterRef('activity_id'), published_at__lte=now,
    ).order_by('-version_number', '-pk').values('pk')[:1]
    versions = ActivityVersion.objects.filter(
        pk=Subquery(latest), activity__is_active=True,
        activity__author__school_id=link.guardian.school_id,
        activity__subject_offering_id__in=enrollments.values('subject_offering_id'),
    ).select_related('activity__subject_offering__subject',
                     'activity__subject_offering__section').order_by('due_at', 'pk')
    submissions = set(ActivitySubmission.objects.filter(
        enrollment__in=enrollments,
        enrollment__subject_offering_id=F('activity__subject_offering_id'),
        activity__author__school_id=link.guardian.school_id,
    ).values_list('activity_id', flat=True))
    result = []
    summary = {'SUBMITTED': 0, 'PENDING': 0, 'OVERDUE': 0}
    for version in versions:
        state = ('SUBMITTED' if version.activity_id in submissions else
                 'OVERDUE' if now >= version.due_at else 'PENDING')
        summary[state] += 1
        if status != 'ALL' and state != status:
            continue
        subject = version.activity.subject_offering
        result.append({'activity_id': version.activity_id,
                       'activity_version_id': version.pk, 'title': version.title,
                       'category': version.category, 'due_at': version.due_at.isoformat(),
                       'subject_offering_id': subject.pk, 'subject': subject.subject.name,
                       'section': subject.section.name, 'status': state})
    response = JsonResponse({'guardian_link_id': link.pk, 'school_id': link.guardian.school_id,
                             'summary': summary, 'total': len(result), 'activities': result})
    response['Cache-Control'] = 'private, no-store'
    return response
