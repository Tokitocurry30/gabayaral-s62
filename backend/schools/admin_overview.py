from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import require_GET

from academics.models import (
    AccessCode,
    SchoolManagementHistory,
)

from academics.enrollment_views import (
    get_role_membership,
)

from academics.management_service import (
    school_resources,
)

from .models import (
    SchoolMembership,
    SchoolRoleAssignment,
    TeacherInvitation,
    GuardianStudentLink,
)

from .guardian_verification_views import (
    reviewable_requests,
)


@require_GET
def school_admin_overview(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    school_id = membership.school_id

    now = timezone.now()

    memberships = SchoolMembership.objects.filter(
        school_id=school_id,
    )

    active_memberships = memberships.filter(
        status=SchoolMembership.Status.ACTIVE,
        user__is_active=True,
    )

    def role_count(role):

        return active_memberships.filter(
            role_assignments__role=role,
            role_assignments__is_active=True,
        ).distinct().count()

    def academic_count(resource_type):

        return school_resources(
            resource_type,
            school_id,
        ).filter(
            is_active=True,
        ).count()

    codes = AccessCode.objects.filter(
        school_id=school_id,
        is_active=True,
        expires_at__gt=now,
    )

    invitations = TeacherInvitation.objects.filter(
        school_id=school_id,
        status=TeacherInvitation.Status.PENDING,
        expires_at__gt=now,
    )

    referrals = reviewable_requests(
        membership,
        administrator=True,
    )

    links = GuardianStudentLink.objects.filter(
        guardian__school_id=school_id,
        section_enrollment__membership__school_id=school_id,
        section_enrollment__section__grade_level__school_id=school_id,
        is_active=True,
    )

    history = SchoolManagementHistory.objects.filter(
        school_id=school_id,
    ).select_related(
        "actor__user",
    )

    return JsonResponse({

        "role": "SCHOOL_ADMIN",

        "school": {
            "id": school_id,
            "name": membership.school.name,
            "code": membership.school.code,
        },

        "administrator": {

            "membership_id": membership.pk,

            "name": (
                membership.user.get_full_name()
                or membership.user.email
            ),

            "email": membership.user.email,
        },

        "statistics": {

            "total_memberships": memberships.count(),

            "active_memberships": (
                active_memberships.count()
            ),

            "pending_memberships": memberships.filter(
                status=SchoolMembership.Status.PENDING,
            ).count(),

            "total_teachers": role_count(
                SchoolRoleAssignment.Role.TEACHER,
            ),

            "total_students": role_count(
                SchoolRoleAssignment.Role.STUDENT,
            ),

            "total_parents": role_count(
                SchoolRoleAssignment.Role.PARENT,
            ),

            "total_grade_levels": academic_count(
                "grade-levels",
            ),

            "total_sections": academic_count(
                "sections",
            ),

            "total_subjects": academic_count(
                "subjects",
            ),

            "total_subject_offerings": academic_count(
                "subject-offerings",
            ),

            "total_teacher_assignments": academic_count(
                "teacher-assignments",
            ),

            "total_section_placements": academic_count(
                "section-enrollments",
            ),

            "total_subject_enrollments": academic_count(
                "subject-enrollments",
            ),

            "pending_teacher_invitations": (
                invitations.count()
            ),

            "active_student_codes": codes.filter(
                code_type=AccessCode.CodeType.STUDENT,
            ).count(),

            "active_parent_codes": codes.filter(
                code_type=AccessCode.CodeType.PARENT,
            ).count(),

            "pending_guardian_referrals": (
                referrals.count()
            ),

            "non_revoked_guardian_links": links.count(),
        },

        "recent_management_actions": [

            {
                "id": record.pk,

                "resource_type": record.resource_type,

                "resource_id": record.resource_id,

                "action": record.action,

                "actor": (
                    record.actor.user.get_full_name()
                    or record.actor.user.email
                ),

                "created_at": record.created_at.isoformat(),
            }

            for record in history[:10]
        ],
    })