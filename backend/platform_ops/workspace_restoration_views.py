"""Read-only restoration readiness; never changes school or academic access."""
from django.http import JsonResponse
from .configuration_views import page_number
from django.db import connection, transaction
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth import get_user_model
from accounts.models import PlatformRoleAssignment
from accounts.views import read_json
from .governance_service import record_governance_action, valid_text
import hashlib
import json
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.views.decorators.cache import never_cache
from schools.models import School, SchoolMembership, SchoolRoleAssignment, GuardianStudentLink
from schools.guardian_views import active_section_placements
from academics.models import (GradeLevelSpace, Section, Subject, SubjectOffering,
                              TeacherAssignment, StudentSectionEnrollment, StudentEnrollment)
from academics.enrollment_views import active_student_enrollments
from .models import GovernanceRequest
from .permissions import require_platform_admin
from .governance_service import serialize_governance_request


def readiness(school):
    sid = school.pk
    # Count raw active flags, not effective access to an inactive school.
    teachers = TeacherAssignment.objects.filter(membership__school_id=sid, is_active=True)
    placements = StudentSectionEnrollment.objects.filter(membership__school_id=sid, is_active=True)
    enrollments = StudentEnrollment.objects.filter(section_enrollment__membership__school_id=sid, is_active=True)
    links = GuardianStudentLink.objects.filter(guardian__school_id=sid, is_active=True)
    valid_placements = active_section_placements(sid)
    valid_enrollments = active_student_enrollments(sid)
    # Existing active_guardian_links requires an active school; evaluate the
    # remaining structural predicates here without enabling the school.
    valid_links = links.filter(guardian__user__is_active=True, guardian__status="ACTIVE",
        guardian__role_assignments__role="PARENT", guardian__role_assignments__is_active=True,
        section_enrollment__in=valid_placements).distinct()
    return {
        "teacher_assignments_requiring_explicit_reactivation": teachers.count(),
        "active_student_placements": placements.count(),
        "structurally_valid_student_placements": valid_placements.count(),
        "active_student_enrollments": enrollments.count(),
        "structurally_valid_student_enrollments": valid_enrollments.count(),
        "active_guardian_links": links.count(),
        "structurally_valid_guardian_links": valid_links.count(),
        "revoked_or_inactive_guardian_links": GuardianStudentLink.objects.filter(guardian__school_id=sid, is_active=False).count(),
        "access_revalidation_complete": False,
        "restoration_execution_enabled": True,
        "reason": "Structural counts are not authorization. Explicit independent revalidation is required.",
    }


@require_GET
@never_cache
def workspace_detail(request, school_id):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    school = School.objects.filter(pk=school_id).first()
    if school is None:
        return JsonResponse({"error": "School not found."}, status=404)
    memberships = SchoolMembership.objects.filter(school=school)
    requests = GovernanceRequest.objects.filter(school=school, request_type__in=["WORKSPACE_DEACTIVATION", "WORKSPACE_RESTORATION"])
    prior = requests.filter(request_type="WORKSPACE_DEACTIVATION", status="EXECUTED", execution_result="SUCCESS").order_by("-executed_at", "-pk").first()
    return JsonResponse({
        "school": {"id": school.pk, "name": school.name, "code": school.code, "is_active": school.is_active,
                   "created_at": school.created_at.isoformat()},
        "memberships": {"total": memberships.count(), "active": memberships.filter(status="ACTIVE", user__is_active=True).count(),
                        "suspended": memberships.filter(status="SUSPENDED").count(),
                        "inactive": memberships.filter(status="INACTIVE").count(), "pending": memberships.filter(status="PENDING").count()},
        "structure": {"grade_levels": GradeLevelSpace.objects.filter(school=school).count(),
                      "sections": Section.objects.filter(grade_level__school=school).count(),
                      "subjects": Subject.objects.filter(school=school).count(),
                      "offerings": SubjectOffering.objects.filter(section__grade_level__school=school, subject__school=school).count()},
        "latest_successful_deactivation": serialize_governance_request(prior) if prior else None,
        "recent_workspace_requests": [serialize_governance_request(r) for r in requests[:20]],
        "restoration_readiness": readiness(school),
    })


@require_http_methods(["GET", "POST"])
@csrf_protect
@never_cache
def restoration_requests(request):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    if request.method == "POST":
        return create_restoration(request)
    records = GovernanceRequest.objects.filter(request_type="WORKSPACE_RESTORATION").select_related("school", "requested_by", "reviewed_by", "prior_deactivation")
    status = request.GET.get("status", "ALL")
    if status != "ALL":
        if status not in GovernanceRequest.Status.values:
            return JsonResponse({"error": "Invalid status."}, status=400)
        records = records.filter(status=status)
    page = page_number(request)
    if page is None:
        return fail("Invalid page.")
    return JsonResponse({"page":page,"page_size":100,"total_requests": records.count(), "requests": [serialize_governance_request(r) for r in records[(page-1)*100:page*100]],
                         "restoration_execution_enabled": True, "request_intake_enabled": True})


def fail(message, status=400):
    return JsonResponse({'error': message}, status=status)


def locked_scope():
    # Infrequent maintenance operation: block concurrent writes, including inserts,
    # to the reviewed relationship tables until this transaction completes.
    if connection.vendor != 'postgresql':
        raise RuntimeError('Restoration requires PostgreSQL.')
    models = (School, SchoolMembership, SchoolRoleAssignment, GuardianStudentLink,
              GradeLevelSpace, Section, Subject, SubjectOffering, TeacherAssignment,
              StudentSectionEnrollment, StudentEnrollment, GovernanceRequest,
              PlatformRoleAssignment, get_user_model())
    names = ', '.join(connection.ops.quote_name(n) for n in sorted({m._meta.db_table for m in models}))
    with connection.cursor() as cursor:
        cursor.execute('LOCK TABLE ' + names + ' IN SHARE ROW EXCLUSIVE MODE')


def latest_deactivation(school):
    return GovernanceRequest.objects.filter(school=school, request_type='WORKSPACE_DEACTIVATION',
        status='EXECUTED', execution_result='SUCCESS').order_by('-executed_at', '-pk').first()


def snapshot(school):
    sid = school.pk
    members = SchoolMembership.objects.filter(school=school, status='ACTIVE', user__is_active=True)
    roles = SchoolRoleAssignment.objects.filter(membership__school=school, is_active=True)
    valid_roles = roles.filter(membership__in=members)
    teachers = TeacherAssignment.objects.filter(membership__school=school, is_active=True)
    valid_teachers = teachers.filter(membership__in=members,
        membership__role_assignments__role='TEACHER', membership__role_assignments__is_active=True,
        subject_offering__is_active=True, subject_offering__section__is_active=True,
        subject_offering__section__grade_level__is_active=True,
        subject_offering__section__grade_level__school=school,
        subject_offering__subject__school=school, subject_offering__subject__is_active=True).distinct()
    placements = StudentSectionEnrollment.objects.filter(membership__school=school, is_active=True)
    enrollments = StudentEnrollment.objects.filter(section_enrollment__membership__school=school, is_active=True)
    links = GuardianStudentLink.objects.filter(guardian__school=school, is_active=True)
    valid_links = links.filter(guardian__in=members, guardian__role_assignments__role='PARENT',
        guardian__role_assignments__is_active=True, section_enrollment__in=active_section_placements(sid),
        verified_by__school=school).distinct()
    pairs = {'roles': (roles, valid_roles), 'teachers': (teachers, valid_teachers),
        'placements': (placements, active_section_placements(sid)),
        'enrollments': (enrollments, active_student_enrollments(sid)), 'guardians': (links, valid_links)}
    def ids(q):
        return list(q.order_by('pk').values_list('pk', flat=True).distinct())
    # Fail closed on inconsistent active flags; never silently reactivate them.
    all_ids = {k: ids(a) for k,(a,b) in pairs.items()}
    valid_ids = {k: ids(b) for k,(a,b) in pairs.items()}
    invalid = {k: sorted(set(all_ids[k])-set(valid_ids[k])) for k in pairs}
    # Fingerprint actual relationship fields as well as IDs to detect changes.
    rows = {}
    for k,(a,b) in pairs.items():
        rows[k] = list(a.order_by('pk').values())
    rows['members'] = list(SchoolMembership.objects.filter(school=school).order_by('pk').values())
    rows['users'] = list(get_user_model().objects.filter(school_memberships__school=school).order_by('pk').values('pk','is_active').distinct())
    for k,q in [('grades',GradeLevelSpace.objects.filter(school=school)),('sections',Section.objects.filter(grade_level__school=school)),('subjects',Subject.objects.filter(school=school)),('offerings',SubjectOffering.objects.filter(section__grade_level__school=school))]:
        rows[k] = list(q.order_by('pk').values())
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()
    return {'ids':valid_ids,'invalid_ids':invalid,'fingerprint':digest}


def create_restoration(request):
    data = read_json(request)
    if not isinstance(data,dict) or type(data.get('school_id')) is not int or not valid_text(data.get('reason'),5000):
        return fail('School ID and reason required.')
    with transaction.atomic():
        locked_scope()
        _, error = require_platform_admin(request)
        if error is not None: return error
        school = School.objects.filter(pk=data['school_id']).first()
        if not school: return fail('School not found.',404)
        prior = latest_deactivation(school)
        if school.is_active or not prior: return fail('Inactive school with successful deactivation required.',409)
        if GovernanceRequest.objects.filter(school=school,request_type='WORKSPACE_RESTORATION',status__in=['PENDING','APPROVED']).exists():
            return fail('Open restoration request already exists.',409)
        record = GovernanceRequest.objects.create(school=school,prior_deactivation=prior,request_type='WORKSPACE_RESTORATION',requested_by=request.user,title='Restore school workspace',reason=data['reason'].strip())
        record_governance_action(record,request.user,'PLATFORM_ADMIN','REQUEST','',record.reason)
        return JsonResponse(serialize_governance_request(record),status=201)


def get_record(request_id):
    return GovernanceRequest.objects.filter(pk=request_id,request_type='WORKSPACE_RESTORATION').select_related('school','requested_by','reviewed_by').first()


@require_GET
@never_cache
def restoration_detail(request, request_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    record = get_record(request_id)
    if not record: return fail('Request not found.',404)
    return JsonResponse({'request':serialize_governance_request(record),'revalidation':snapshot(record.school),'approved_review':record.restoration_review})


@require_POST
@csrf_protect
@never_cache
def restoration_review(request, request_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    data = read_json(request)
    if not isinstance(data,dict) or data.get('decision') not in ['APPROVE','REJECT'] or not valid_text(data.get('reason'),5000):
        return fail('Decision and reason required.')
    with transaction.atomic():
        locked_scope()
        _, error = require_platform_admin(request)
        if error is not None: return error
        record = get_record(request_id)
        if not record: return fail('Request not found.',404)
        if record.requested_by_id == request.user.pk: return fail('Independent reviewer required.',403)
        prior = latest_deactivation(record.school)
        if record.status != 'PENDING' or record.school.is_active or not prior or prior.pk != record.prior_deactivation_id:
            return fail('Request no longer eligible.',409)
        if data['decision']=='APPROVE':
            current = snapshot(record.school)
            if any(current['invalid_ids'].values()): return fail('Inconsistent active access records require correction before restoration.',409)
            if data.get('fingerprint') != current['fingerprint'] or data.get('reviewed_ids') != current['ids']:
                return fail('Review every current access record explicitly.',409)
            if not current['ids']['roles'] or not SchoolRoleAssignment.objects.filter(pk__in=current['ids']['roles'],role='SCHOOL_ADMIN').exists():
                return fail('An eligible School Administrator is required.',409)
            if data.get('eligibility_confirmed') is not True or data.get('retention_integrity_confirmed') is not True or data.get('holds_cleared') is not True:
                return fail('Eligibility, retention integrity and hold clearance must be confirmed.')
            record.restoration_review=current
        record.status='APPROVED' if data['decision']=='APPROVE' else 'REJECTED'
        record.reviewed_by=request.user; record.reviewed_at=timezone.now(); record.review_reason=data['reason'].strip()
        record.save(update_fields=['status','reviewed_by','reviewed_at','review_reason','restoration_review'])
        record_governance_action(record,request.user,'PLATFORM_ADMIN',data['decision'],'PENDING',record.review_reason + ('\nEligibility, retention integrity and hold clearance attested; exact access snapshot approved.' if data['decision']=='APPROVE' else ''))
        return JsonResponse(serialize_governance_request(record))


@require_POST
@csrf_protect
@never_cache
def restoration_execute(request, request_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    data=read_json(request)
    if not isinstance(data,dict) or data.get('confirm_restoration') is not True or not valid_text(data.get('reason'),5000):
        return fail('Explicit confirmation and reason required.')
    with transaction.atomic():
        locked_scope()
        _, error = require_platform_admin(request)
        if error is not None: return error
        record=get_record(request_id)
        if not record: return fail('Request not found.',404)
        if record.requested_by_id==request.user.pk: return fail('Requester cannot execute restoration.',403)
        prior=latest_deactivation(record.school)
        if record.status!='APPROVED' or record.school.is_active or not prior or prior.pk!=record.prior_deactivation_id:
            return fail('Approved current restoration required.',409)
        if not PlatformRoleAssignment.objects.filter(user_id=record.reviewed_by_id,user__is_active=True,role='PLATFORM_ADMIN',is_active=True).exists():
            return fail('Reviewer authority no longer active.',409)
        current=snapshot(record.school)
        if current!=record.restoration_review or any(current['invalid_ids'].values()):
            return fail('Access changed after review; cancel and request fresh review.',409)
        record.school.is_active=True; record.school.save(update_fields=['is_active'])
        record.status='EXECUTED'; record.executed_by=request.user; record.executed_at=timezone.now(); record.execution_result='SUCCESS'
        record.save(update_fields=['status','executed_by','executed_at','execution_result'])
        record_governance_action(record,request.user,'PLATFORM_ADMIN','RESTORE','APPROVED',data['reason'].strip())
        return JsonResponse(serialize_governance_request(record))


@require_POST
@csrf_protect
@never_cache
def restoration_cancel(request,request_id):
    _,error=require_platform_admin(request)
    if error is not None: return error
    data=read_json(request)
    if not isinstance(data,dict) or not valid_text(data.get('reason'),5000): return fail('Reason required.')
    with transaction.atomic():
        locked_scope()
        _,error=require_platform_admin(request)
        if error is not None: return error
        record=get_record(request_id)
        if not record: return fail('Request not found.',404)
        if record.status not in ['PENDING','APPROVED']: return fail('Open request required.',409)
        previous=record.status; record.status='CANCELLED'; record.save(update_fields=['status'])
        record_governance_action(record,request.user,'PLATFORM_ADMIN','CANCEL',previous,data['reason'].strip())
        return JsonResponse(serialize_governance_request(record))
