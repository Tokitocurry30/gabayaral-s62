from academics.models import TeacherAssignment

from .models import (
    SchoolMembership,
    SchoolRoleAssignment,
    GuardianConnectionRequest,
)

from .guardian_views import active_section_placements


# ==========================================
# AUTHORIZED TEACHER SECTIONS
# ==========================================

def teacher_section_ids(membership):

    return TeacherAssignment.objects.filter(
        membership=membership,
        is_active=True,
        subject_offering__is_active=True,
        subject_offering__subject__is_active=True,
        subject_offering__subject__school_id=membership.school_id,
        subject_offering__section__is_active=True,
        subject_offering__section__grade_level__is_active=True,
        subject_offering__section__grade_level__school_id=membership.school_id,
    ).values_list(
        "subject_offering__section_id",
        flat=True,
    )


# ==========================================
# ACTIVE GUARDIAN REQUESTS
# ==========================================

def eligible_guardian_requests(membership):

    placements = active_section_placements(
        membership.school_id,
    )

    return GuardianConnectionRequest.objects.filter(
        guardian__school_id=membership.school_id,
        guardian__status=SchoolMembership.Status.ACTIVE,
        guardian__user__is_active=True,
        guardian__role_assignments__role=(
            SchoolRoleAssignment.Role.PARENT
        ),
        guardian__role_assignments__is_active=True,
        section_enrollment_id__in=placements.values("pk"),
        status=GuardianConnectionRequest.Status.PENDING,
    )


# ==========================================
# SERIALIZE GUARDIAN REQUEST
# ==========================================

def serialize_guardian_request(record):

    placement = record.section_enrollment

    student = placement.membership.user

    guardian = record.guardian.user

    referral = getattr(record, "referral", None)

    return {

        "id": record.pk,

        "guardian_name": (
            guardian.get_full_name()
            or guardian.email
        ),

        "guardian_email": guardian.email,

        "student_name": (
            student.get_full_name()
            or student.email
        ),

        "section_enrollment_id": placement.pk,

        "section": placement.section.name,

        "grade_level": (
            placement.section.grade_level.name
        ),

        "relationship": record.relationship,

        "status": record.status,

        "is_referred": referral is not None,

        "referral_reason": (
            referral.reason if referral else None
        ),

        "created_at": record.created_at.isoformat(),
    }
