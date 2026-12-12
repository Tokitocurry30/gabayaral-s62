from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db.models import F, OuterRef, Subquery
from django.utils import timezone
from academics.enrollment_views import active_student_enrollments
from assessments.models import ActivityVersion, ActivitySubmission, QuizVersion, Quiz, QuizAttempt, RevisionRequest
from communications.notification_service import create_notification_event


class Command(BaseCommand):
    help = "Create in-app reminders for upcoming deadlines within 24 hours."

    def handle(self, *args, **options):
        now = timezone.now()
        until = now + timedelta(hours=24)
        latest = ActivityVersion.objects.filter(activity_id=OuterRef('activity_id'), published_at__lte=now).order_by('-version_number', '-pk').values('pk')[:1]
        for v in ActivityVersion.objects.filter(pk=Subquery(latest), activity__is_active=True, due_at__gt=now, due_at__lte=until).select_related('activity__author'):
            a = v.activity
            enrolled = active_student_enrollments(a.author.school_id).filter(subject_offering_id=a.subject_offering_id).exclude(pk__in=ActivitySubmission.objects.filter(activity=a).values('enrollment_id'))
            self.notify(a.author.school_id, 'ACTIVITY_DEADLINE', v.pk, v.due_at, enrolled, activity=a)
        latest = QuizVersion.objects.filter(quiz_id=OuterRef('quiz_id'), published_at__lte=now).order_by('-version_number', '-pk').values('pk')[:1]
        for v in QuizVersion.objects.filter(pk=Subquery(latest), quiz__status=Quiz.Status.PUBLISHED, available_until__gt=now, available_until__lte=until).select_related('quiz__author'):
            q = v.quiz
            enrolled = active_student_enrollments(q.author.school_id).filter(subject_offering_id=q.subject_offering_id).exclude(pk__in=QuizAttempt.objects.filter(version=v, status=QuizAttempt.Status.SUBMITTED).values('enrollment_id'))
            self.notify(q.author.school_id, 'QUIZ_DEADLINE', v.pk, v.available_until, enrolled, quiz_version=v)
        for r in RevisionRequest.objects.filter(response_version__isnull=True, due_at__gt=now, due_at__lte=until, submission__activity__is_active=True, reviewed_version__submission_id=F('submission_id'), reviewed_version__activity_version__activity_id=F('submission__activity_id'), reviewed_version__activity_version__published_at__lte=now).select_related('submission__activity__author'):
            a = r.submission.activity
            if r.requested_by_id != a.author_id:
                continue
            enrolled = active_student_enrollments(a.author.school_id).filter(pk=r.submission.enrollment_id, subject_offering_id=a.subject_offering_id)
            self.notify(a.author.school_id, 'REVISION_DEADLINE', r.pk, r.due_at, enrolled, revision_request=r)
        self.stdout.write(self.style.SUCCESS('Deadline reminder processing finished.'))

    def notify(self, school_id, kind, source_id, due_at, enrollments, **source):
        ids = set(enrollments.values_list('section_enrollment__membership_id', flat=True))
        if ids:
            create_notification_event(school_id=school_id, event_type=kind, title='Upcoming deadline', message='Check your academic calendar for an upcoming deadline.', idempotency_key=f'{kind}:{source_id}:{due_at.isoformat()}', recipient_ids=ids, **source)
