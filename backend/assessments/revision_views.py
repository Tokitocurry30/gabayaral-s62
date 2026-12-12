from communications.notification_service import notify_revision_requested
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from accounts.views import read_json
from academics.views import valid_id
from academics.enrollment_views import get_role_membership, active_student_enrollments
from schools.models import SchoolRoleAssignment
from .activity_service import student_activities, teacher_activities
from .models import ActivitySubmission, ActivityGrade, SubmissionVersion, SubmissionAttachment, RevisionRequest
from .submission_storage import SubmissionError, validate_files, validate_link, store_file, cleanup_files


def scoped(request, role):
    membership, error = get_role_membership(request, role)
    if error is not None:
        return None, error
    if role == SchoolRoleAssignment.Role.STUDENT:
        activities, enrollments = student_activities(membership)
    else:
        activities = teacher_activities(membership)
        enrollments = active_student_enrollments(membership.school_id)
    return ActivitySubmission.objects.filter(activity__in=activities, enrollment__in=enrollments,
        enrollment__subject_offering_id=F('activity__subject_offering_id')), None


def fail(message, status=400):
    return JsonResponse({'error': message}, status=status)


def version_data(v):
    return {'id': v.pk, 'version_number': v.version_number, 'activity_version_id': v.activity_version_id,
            'method': v.method, 'external_url': v.external_url, 'legacy_answer': v.legacy_answer,
            'submitted_at': v.submitted_at.isoformat(), 'attachments': list(v.attachments.values('id','original_filename','content_type','size_bytes'))}


def revision_data(r):
    return {'id': r.pk, 'reviewed_version_id': r.reviewed_version_id, 'response_version_id': r.response_version_id,
            'instructions': r.instructions, 'due_at': r.due_at.isoformat(), 'created_at': r.created_at.isoformat(),
            'status': 'ANSWERED' if r.response_version_id else 'EXPIRED' if timezone.now() >= r.due_at else 'PENDING'}


def history(request, submission_id, role):
    qs, error = scoped(request, role)
    if error is not None: return error
    if not valid_id(submission_id): return fail('Invalid submission ID.')
    s = qs.filter(pk=submission_id).first()
    if s is None: return fail('Submission not found.',404)
    versions = s.versions.filter(activity_version__activity_id=s.activity_id)
    revisions = s.revision_requests.filter(reviewed_version__submission_id=s.pk, reviewed_version__activity_version__activity_id=s.activity_id)
    return JsonResponse({'submission_id':s.pk,'versions':[version_data(v) for v in versions], 'revisions':[revision_data(r) for r in revisions]})


@require_GET
def student_submission_history(request, submission_id):
    return history(request, submission_id, SchoolRoleAssignment.Role.STUDENT)


@require_GET
def teacher_submission_history(request, submission_id):
    return history(request, submission_id, SchoolRoleAssignment.Role.TEACHER)


@require_POST
@csrf_protect
def request_revision(request, submission_id):
    qs, error = scoped(request, SchoolRoleAssignment.Role.TEACHER)
    if error is not None: return error
    data = read_json(request)
    if not valid_id(submission_id) or not isinstance(data,dict): return fail('Invalid request.')
    instructions = data.get('instructions')
    reviewed_id = data.get('reviewed_version_id')
    try:
        due = parse_datetime(data.get('due_at',''))
    except (TypeError, ValueError, OverflowError):
        due = None
    if not isinstance(instructions,str) or not instructions.strip() or len(instructions)>20000 or not valid_id(reviewed_id) or due is None or timezone.is_naive(due):
        return fail('Valid instructions, reviewed version and timezone-aware deadline required.')
    with transaction.atomic():
        s = qs.filter(pk=submission_id).select_for_update(of=('self',)).first()
        if s is None: return fail('Submission not found.',404)
        if due <= timezone.now(): return fail('Revision deadline must be in the future.')
        v = s.versions.first()
        if v is None or v.pk != reviewed_id or v.activity_version.activity_id != s.activity_id: return fail('Refresh the latest submission version.',409)
        if ActivityGrade.objects.filter(submission=s).exists(): return fail('Graded submissions require the grade review workflow.',409)
        if s.revision_requests.filter(response_version__isnull=True).exists(): return fail('An unanswered revision already exists.',409)
        membership, error = get_role_membership(request, SchoolRoleAssignment.Role.TEACHER)
        if error is not None: return error
        r = RevisionRequest.objects.create(submission=s, reviewed_version=v, requested_by=membership, instructions=instructions.strip(), due_at=due)
        notify_revision_requested(r)
        return JsonResponse({'revision':revision_data(r)},status=201)


@require_POST
@csrf_protect
def respond_revision(request, submission_id, revision_id):
    qs,error = scoped(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None: return error
    if not valid_id(submission_id) or not valid_id(revision_id): return fail('Invalid ID.')
    multipart = request.content_type == 'multipart/form-data'
    data = request.POST if multipart else read_json(request)
    if not multipart and not isinstance(data,dict): return fail('Invalid request.')
    method = data.get('method')
    version_id = data.get('activity_version_id')
    if multipart:
        try: version_id = int(version_id)
        except (TypeError,ValueError): version_id = None
    files = request.FILES.getlist('files') if multipart else []
    url = data.get('external_url','')
    stored=[]
    try:
        with transaction.atomic():
            s = qs.filter(pk=submission_id).select_for_update(of=('self',)).first()
            if s is None: raise SubmissionError('Submission not found.',404)
            r = s.revision_requests.filter(pk=revision_id).select_for_update().first()
            if r is None: raise SubmissionError('Revision not found.',404)
            latest = s.versions.first()
            if r.response_version_id or latest is None or latest.pk != r.reviewed_version_id or latest.activity_version.activity_id != s.activity_id:
                raise SubmissionError('Revision unavailable.',409)
            if ActivityGrade.objects.filter(submission=s).exists(): raise SubmissionError('Submission already graded.',409)
            v = latest.activity_version
            if not valid_id(version_id) or version_id != v.pk: raise SubmissionError('Incorrect activity version.',409)
            if timezone.now() >= r.due_at: raise SubmissionError('Revision deadline passed.',409)
            if data.get('answer'): raise SubmissionError('Text answers are not supported.')
            if method == 'FILE' and v.allow_file and multipart and not url:
                validate_files(files)
                for upload in files: stored.append(store_file(upload))
            elif method == 'LINK' and v.allow_link and not multipart:
                url = validate_link(url)
            else: raise SubmissionError('Submission method not allowed.')
            now = timezone.now()
            if now >= r.due_at: raise SubmissionError('Revision deadline passed.',409)
            sv = SubmissionVersion.objects.create(submission=s, activity_version=v, version_number=latest.version_number+1, method=method, external_url=url if method=='LINK' else '', submitted_at=now)
            for metadata in stored: SubmissionAttachment.objects.create(submission_version=sv, **metadata)
            r.response_version=sv
            r.save(update_fields=['response_version'])
            result={'submission_id':s.pk,'version':version_data(sv),'revision':revision_data(r)}
    except SubmissionError as exc:
        cleanup_files(stored)
        return fail(str(exc),exc.status)
    except Exception:
        cleanup_files(stored)
        raise
    return JsonResponse(result,status=201)
