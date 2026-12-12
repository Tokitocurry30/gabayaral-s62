from communications.notification_service import notify_activity_release
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from accounts.views import read_json
from academics.enrollment_views import get_role_membership, active_student_enrollments
from schools.models import SchoolRoleAssignment
from .activity_service import teacher_activities
from .models import ActivitySubmission, ActivityGrade
from .grade_service import sync_activity_grade, snapshot, persist


@require_POST
@csrf_protect
def release_activity_grade(request, submission_id):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
    if error is not None:
        return error
    data = read_json(request)
    if not isinstance(data, dict) or any(type(data.get(k, False)) is not bool for k in ("release_grade", "release_feedback")):
        return JsonResponse({"error": "Invalid release settings."}, status=400)
    if not (data.get("release_grade") or data.get("release_feedback")):
        return JsonResponse({"error": "Select a release action."}, status=400)
    with transaction.atomic():
        submission = ActivitySubmission.objects.select_for_update(of=("self",)).filter(
            pk=submission_id, activity__in=teacher_activities(membership),
            enrollment__in=active_student_enrollments(membership.school_id),
            enrollment__subject_offering_id=F("activity__subject_offering_id")).first()
        if submission is None:
            return JsonResponse({"error": "Submission not found."}, status=404)
        grade = ActivityGrade.objects.filter(submission=submission).first()
        if grade is None:
            return JsonResponse({"error": "Grade the submission first."}, status=409)
        record = sync_activity_grade(grade)
        before = snapshot(record)
        now = timezone.now()
        if data.get("release_grade") and record.grade_released_at is None:
            record.grade_released_at = now
        if data.get("release_feedback") and record.feedback_released_at is None:
            record.feedback_released_at = now
        persist(record, before, membership, "Teacher activity release")
        notify_activity_release(record, before)
    return JsonResponse({"grade_record_id": record.pk, **snapshot(record)})
