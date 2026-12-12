"""Parent notification visibility is derived from current authorized academic scope."""
from django.db.models import Q, F
from django.utils import timezone
from academics.enrollment_views import active_student_enrollments
from schools.guardian_views import active_guardian_links
from assessments.models import GradeRecord
from .models import Notification, NotificationEvent


def eligible_events(school_id, placements):
    now = timezone.now()
    enrollments = active_student_enrollments(school_id).filter(section_enrollment_id__in=placements)
    offerings = enrollments.values('subject_offering_id')
    records = GradeRecord.objects.filter(enrollment__in=enrollments).filter(
        Q(activity_submission__isnull=False, quiz_attempt__isnull=True,
          activity_submission__enrollment_id=F('enrollment_id'),
          activity_submission__activity__subject_offering_id=F('enrollment__subject_offering_id'),
          activity_submission__activity__author__school_id=school_id)
        | Q(activity_submission__isnull=True, quiz_attempt__isnull=False,
            quiz_attempt__enrollment_id=F('enrollment_id'),
            quiz_attempt__version__quiz__subject_offering_id=F('enrollment__subject_offering_id'),
            quiz_attempt__version__quiz__author__school_id=school_id,
            quiz_attempt__status='SUBMITTED')
    ).filter(Q(graded_by__isnull=True) | Q(graded_by__school_id=school_id))
    scores = records.filter(grade_released_at__lte=now)
    feedback = records.filter(feedback_released_at__lte=now)
    return NotificationEvent.objects.filter(school_id=school_id).filter(
        Q(event_type='ANNOUNCEMENT', announcement_version__published_at__lte=now,
          announcement_version__announcement__author__school_id=school_id,
          announcement_version__targets__subject_offering_id__in=offerings)
        | Q(event_type='ACTIVITY', activity__author__school_id=school_id,
            activity__is_active=True, activity__subject_offering_id__in=offerings,
            activity__versions__published_at__lte=now)
        | Q(event_type='QUIZ', quiz_version__published_at__lte=now,
            quiz_version__quiz__status='PUBLISHED', quiz_version__quiz__author__school_id=school_id,
            quiz_version__quiz__subject_offering_id__in=offerings)
        | Q(event_type='ACTIVITY_GRADE_RELEASED', grade_record__in=scores)
        | Q(event_type='ACTIVITY_FEEDBACK_RELEASED', grade_record__in=feedback)
        | Q(event_type='GRADE_RELEASED', quiz_attempt_id__in=scores.exclude(quiz_attempt__isnull=True).values('quiz_attempt_id'))
        | Q(event_type='FEEDBACK_RELEASED', quiz_attempt_id__in=feedback.exclude(quiz_attempt__isnull=True).values('quiz_attempt_id'))
    ).distinct()


def deliver_parent_receipts(event):
    # Publication and grade release only; never forward private review content.
    if event.event_type not in {'ANNOUNCEMENT', 'ACTIVITY', 'QUIZ', 'ACTIVITY_GRADE_RELEASED', 'ACTIVITY_FEEDBACK_RELEASED', 'GRADE_RELEASED', 'FEEDBACK_RELEASED'}:
        return
    links = active_guardian_links(event.school_id).values_list('guardian_id', 'section_enrollment_id')
    by_guardian = {}
    for guardian, placement in links:
        by_guardian.setdefault(guardian, set()).add(placement)
    recipients = [guardian for guardian, placements in by_guardian.items()
                  if eligible_events(event.school_id, placements).filter(pk=event.pk).exists()]
    Notification.objects.bulk_create([Notification(event=event, recipient_id=pk, recipient_role='PARENT') for pk in recipients], ignore_conflicts=True)


def parent_notifications(membership):
    placements = active_guardian_links(membership.school_id).filter(guardian=membership).values('section_enrollment_id')
    return Notification.objects.filter(recipient=membership, recipient_role='PARENT',
        event__in=eligible_events(membership.school_id, placements)).select_related('event').order_by('-created_at', '-pk')


def serialize_parent_notification(receipt):
    # Never return student-specific source identifiers or original message text.
    event = receipt.event
    titles = {'ANNOUNCEMENT':'New announcement', 'ACTIVITY':'New activity', 'QUIZ':'New quiz',
              'ACTIVITY_GRADE_RELEASED':'Activity grade released', 'ACTIVITY_FEEDBACK_RELEASED':'Activity feedback released',
              'GRADE_RELEASED':'Quiz grade released', 'FEEDBACK_RELEASED':'Quiz feedback released'}
    return {'id':receipt.pk, 'event_type':event.event_type, 'title':titles[event.event_type],
            'message':'Open your linked child’s academic portal to view available information.',
            'is_read':receipt.is_read, 'read_at':receipt.read_at.isoformat() if receipt.read_at else None,
            'created_at':receipt.created_at.isoformat()}
