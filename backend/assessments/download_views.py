import os
import re
import stat

from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET
from django.db.models import F

from academics.enrollment_views import get_role_membership, active_student_enrollments
from schools.models import SchoolRoleAssignment
from .activity_service import student_activities, teacher_activities
from .models import SubmissionAttachment
from .submission_storage import private_root


def not_found():
    return JsonResponse({'error': 'Attachment not found.'}, status=404)


@require_GET
def download_submission_attachment(request, attachment_id):
    if not request.user.is_authenticated or not request.user.is_active:
        return JsonResponse({'error': 'Authentication required.'}, status=401)
    if not 0 < attachment_id <= 9223372036854775807:
        return not_found()

    base = SubmissionAttachment.objects.filter(
        pk=attachment_id,
        submission_version__method='FILE',
        submission_version__activity_version__activity_id=F('submission_version__submission__activity_id'),
        submission_version__submission__enrollment__subject_offering_id=F('submission_version__submission__activity__subject_offering_id'),
    )
    attachment = None
    for role in (SchoolRoleAssignment.Role.STUDENT, SchoolRoleAssignment.Role.TEACHER):
        membership, error = get_role_membership(request, role)
        if error is not None or membership is None:
            continue
        if role == SchoolRoleAssignment.Role.STUDENT:
            activities, enrollments = student_activities(membership)
        else:
            activities = teacher_activities(membership)
            enrollments = active_student_enrollments(membership.school_id)
        attachment = base.filter(
            submission_version__submission__activity__in=activities,
            submission_version__submission__enrollment__in=enrollments,
        ).first()
        if attachment is not None:
            break
    if attachment is None:
        return not_found()

    if not re.fullmatch(r'[0-9a-f]{64}', attachment.storage_key):
        return not_found()
    if settings.GABAYARAL_ENVIRONMENT in {"STAGING", "PRODUCTION"} and not getattr(settings, "PRIVATE_SUBMISSION_ROOT", None):
        return JsonResponse({"error": "Private file storage is unavailable."}, status=503)
    root = private_root()
    path = root / attachment.storage_key
    stream = None
    try:
        if path.is_symlink() or path.resolve().parent != root:
            return not_found()
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NONBLOCK', 0))
        stream = os.fdopen(fd, 'rb')
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != attachment.size_bytes:
            stream.close()
            return not_found()
        filename = re.sub(r'[\x00-\x1f\x7f/\\]', '_', attachment.original_filename) or 'attachment'
        response = FileResponse(stream, as_attachment=True, filename=filename, content_type='application/octet-stream')
    except (OSError, ValueError, RuntimeError):
        if stream is not None:
            stream.close()
        return not_found()
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Referrer-Policy'] = 'no-referrer'
    return response
