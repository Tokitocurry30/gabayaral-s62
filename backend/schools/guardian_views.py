from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import (
    require_GET,
    require_POST,
    require_http_methods,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from academics.models import StudentSectionEnrollment

from academics.views import (
    authorize_school_admin,
    valid_id,
)

from academics.enrollment_views import get_role_membership

from .models import (
    SchoolMembership,
    SchoolRoleAssignment,
    GuardianConnectionRequest,
    GuardianStudentLink,
)


# ==========================================
# ACTIVE SECTION PLACEMENTS
# ==========================================

def active_section_placements(school_id):

    return StudentSectionEnrollment.objects.filter(
        is_active=True,
        membership__school_id=school_id,
        membership__user__is_active=True,
        membership__status=SchoolMembership.Status.ACTIVE,
        membership__role_assignments__role=(
            SchoolRoleAssignment.Role.STUDENT
        ),
        membership__role_assignments__is_active=True,
        section__is_active=True,
        section__grade_level__is_active=True,
        section__grade_level__school_id=school_id,
    ).distinct()


# ==========================================
# VERIFIED GUARDIAN LINKS
# ==========================================

def active_guardian_links(school_id):

    return GuardianStudentLink.objects.filter(
        is_active=True,
        guardian__school_id=school_id,
        guardian__school__is_active=True,
        guardian__user__is_active=True,
        guardian__status=SchoolMembership.Status.ACTIVE,
        guardian__role_assignments__role=(
            SchoolRoleAssignment.Role.PARENT
        ),
        guardian__role_assignments__is_active=True,
        section_enrollment__in=active_section_placements(
            school_id
        ),
    ).distinct()


# ==========================================
# PARENT - CONNECTION REQUESTS
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def parent_connection_requests(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return error

    if request.method == "GET":

        records = GuardianConnectionRequest.objects.filter(
            guardian=membership,
            section_enrollment__membership__school_id=(
                membership.school_id
            ),
            section_enrollment__section__grade_level__school_id=(
                membership.school_id
            ),
        ).order_by("-created_at")

        return JsonResponse({
            "requests": [
                {
                    "id": record.pk,
                    "relationship": record.relationship,
                    "status": record.status,
                    "created_at": record.created_at.isoformat(),
                }
                for record in records
            ]
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    enrollment_id = data.get("section_enrollment_id")
    relationship = data.get("relationship")

    if not valid_id(enrollment_id):
        return JsonResponse(
            {"error": "Invalid connection reference."},
            status=400,
        )

    if (
        not isinstance(relationship, str)
        or not relationship.strip()
        or len(relationship.strip()) > 50
    ):
        return JsonResponse(
            {"error": "Valid relationship is required."},
            status=400,
        )

    placement = active_section_placements(
        membership.school_id
    ).filter(pk=enrollment_id).first()

    # Generic response avoids revealing student information.

    response = {
        "message": (
            "Connection request received. "
            "Please contact the school administrator for verification."
        )
    }

    if placement is None:
        return JsonResponse(response, status=202)

    with transaction.atomic():

        SchoolMembership.objects.select_for_update().get(
            pk=membership.pk
        )

        if not GuardianStudentLink.objects.filter(
            guardian=membership,
            section_enrollment=placement,
            is_active=True,
        ).exists():

            GuardianConnectionRequest.objects.get_or_create(
                guardian=membership,
                section_enrollment=placement,
                status=GuardianConnectionRequest.Status.PENDING,
                defaults={
                    "relationship": relationship.strip(),
                },
            )

    return JsonResponse(response, status=202)


# ==========================================
# SCHOOL ADMIN - VIEW REQUESTS
# ==========================================

@require_GET
def admin_guardian_requests(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    records = GuardianConnectionRequest.objects.filter(
        guardian__school=school,
        section_enrollment__membership__school=school,
        section_enrollment__section__grade_level__school=school,
    ).select_related(
        "guardian__user",
        "section_enrollment__membership__user",
        "section_enrollment__section__grade_level",
    ).order_by("-created_at")

    return JsonResponse({
        "requests": [
            {
                "id": record.pk,
                "guardian_name": (
                    record.guardian.user.get_full_name()
                ),
                "guardian_email": record.guardian.user.email,
                "student_name": (
                    record.section_enrollment
                    .membership.user.get_full_name()
                ),
                "section_enrollment_id": (
                    record.section_enrollment_id
                ),
                "section": (
                    record.section_enrollment.section.name
                ),
                "relationship": record.relationship,
                "status": record.status,
                "created_at": record.created_at.isoformat(),
            }
            for record in records
        ]
    })


# ==========================================
# SCHOOL ADMIN - REVIEW REQUEST
# ==========================================

@require_POST
@csrf_protect
def review_guardian_request(request, request_id):

    admin, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if not valid_id(request_id):
        return JsonResponse(
            {"error": "Invalid request ID."},
            status=400,
        )

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    decision = data.get("decision")

    if decision not in ("APPROVE", "REJECT"):
        return JsonResponse(
            {"error": "Invalid review decision."},
            status=400,
        )

    if (
        decision == "APPROVE"
        and data.get("identity_verified") is not True
    ):
        return JsonResponse(
            {"error": "Guardian identity must be verified first."},
            status=400,
        )

    with transaction.atomic():

        record = GuardianConnectionRequest.objects.select_for_update().filter(
            pk=request_id,
            guardian__school_id=admin.school_id,
            section_enrollment__membership__school_id=admin.school_id,
            section_enrollment__section__grade_level__school_id=(
                admin.school_id
            ),
        ).first()

        if record is None:
            return JsonResponse(
                {"error": "Connection request not found."},
                status=404,
            )

        if record.status != GuardianConnectionRequest.Status.PENDING:
            return JsonResponse(
                {"error": "Request has already been reviewed."},
                status=409,
            )

        if decision == "APPROVE":

            guardian_valid = SchoolMembership.objects.filter(
                pk=record.guardian_id,
                school_id=admin.school_id,
                status=SchoolMembership.Status.ACTIVE,
                user__is_active=True,
                role_assignments__role=(
                    SchoolRoleAssignment.Role.PARENT
                ),
                role_assignments__is_active=True,
            ).exists()

            placement_valid = active_section_placements(
                admin.school_id
            ).filter(
                pk=record.section_enrollment_id
            ).exists()

            if not guardian_valid or not placement_valid:
                return JsonResponse(
                    {"error": "Guardian or student is inactive."},
                    status=409,
                )

            link, created = GuardianStudentLink.objects.get_or_create(
                guardian_id=record.guardian_id,
                section_enrollment_id=record.section_enrollment_id,
                defaults={
                    "relationship": record.relationship,
                    "verified_by": admin,
                },
            )

            if not created and not link.is_active:
                return JsonResponse(
                    {"error": "An inactive guardian link already exists."},
                    status=409,
                )

            record.status = GuardianConnectionRequest.Status.APPROVED

        else:

            record.status = GuardianConnectionRequest.Status.REJECTED

        record.reviewed_by = admin
        record.reviewed_at = timezone.now()

        record.save(update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
        ])

    return JsonResponse({
        "message": "Connection request reviewed successfully.",
        "request_id": record.pk,
        "status": record.status,
    })


# ==========================================
# PARENT - MY CHILDREN
# ==========================================

@require_GET
def parent_children(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.PARENT,
    )

    if error is not None:
        return error

    links = active_guardian_links(
        membership.school_id
    ).filter(
        guardian=membership,
    ).select_related(
        "section_enrollment__membership__user",
        "section_enrollment__section__grade_level",
    )

    return JsonResponse({
        "children": [
            {
                "guardian_link_id": link.pk,
                "student_id": (
                    link.section_enrollment.membership.user_id
                ),
                "student_name": (
                    link.section_enrollment
                    .membership.user.get_full_name()
                ),
                "relationship": link.relationship,
                "section": link.section_enrollment.section.name,
                "grade_level": (
                    link.section_enrollment
                    .section.grade_level.name
                ),
            }
            for link in links
        ]
    })