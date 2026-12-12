
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from academics.models import (
    SubjectOffering,
    TeacherAssignment,
)

from communications.school_admin_notification_service import (
    notify_school_admins,
)

from .models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
    TeacherInvitation,
)

from .invitation_service import hash_invitation_token


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# ACCEPT TEACHER INVITATION
# ==========================================

@require_POST
@csrf_protect
def accept_teacher_invitation(request):

    if not request.user.is_authenticated:
        return error_response(
            "Authentication required.",
            401,
        )

    if not request.user.is_active:
        return error_response(
            "Account is inactive.",
            403,
        )

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    token = data.get("invitation_code")

    if (
        not isinstance(token, str)
        or not token.strip()
        or len(token) > 200
    ):
        return error_response("Invalid invitation code.")

    token_hash = hash_invitation_token(token.strip())

    with transaction.atomic():

        invitation_reference = (
            TeacherInvitation.objects.filter(
                token_hash=token_hash,
            ).first()
        )

        if invitation_reference is None:
            return error_response(
                "Invalid or unavailable invitation.",
                404,
            )

        school = School.objects.select_for_update().filter(
            pk=invitation_reference.school_id,
            is_active=True,
        ).first()

        if school is None:
            return error_response(
                "School is unavailable.",
                403,
            )

        invitation = (
            TeacherInvitation.objects
            .select_for_update()
            .filter(
                pk=invitation_reference.pk,
                school=school,
                token_hash=token_hash,
            ).first()
        )

        if invitation is None:
            return error_response(
                "Invalid or unavailable invitation.",
                404,
            )

        user = get_user_model().objects.select_for_update().get(
            pk=request.user.pk,
        )

        if not user.is_active:
            return error_response(
                "Account is inactive.",
                403,
            )

        # The invitation must belong to this account.

        if (
            invitation.email.strip().lower()
            != user.email.strip().lower()
        ):
            return error_response(
                "Invalid or unavailable invitation.",
                404,
            )

        # Production acceptance requires verified email.
        # Local demonstration bypass is disabled by default.

        email_verified = getattr(
            user,
            "is_email_verified",
            False,
        ) is True

        demo_allowed = (
            settings.DEBUG
            and getattr(
                settings,
                "ALLOW_DEMO_INVITATION_ACCEPTANCE",
                False,
            )
        )

        if not email_verified and not demo_allowed:
            return error_response(
                "Verified email is required.",
                403,
            )

        if invitation.status != TeacherInvitation.Status.PENDING:
            return error_response(
                "Invitation is no longer pending.",
                409,
            )

        now = timezone.now()

        if invitation.expires_at <= now:

            invitation.status = TeacherInvitation.Status.EXPIRED

            invitation.save(
                update_fields=["status"],
            )

            return error_response(
                "Invitation has expired.",
                409,
            )

        # Recheck the issuing administrator.

        issuer_authorized = (
            SchoolRoleAssignment.objects.filter(
                membership=invitation.invited_by,
                membership__school=school,
                membership__status=SchoolMembership.Status.ACTIVE,
                membership__user__is_active=True,
                role=SchoolRoleAssignment.Role.SCHOOL_ADMIN,
                is_active=True,
            ).exists()
        )

        if not issuer_authorized:
            return error_response(
                "Invitation requires administrator review.",
                409,
            )

        # Validate exact subject offerings.

        offering_ids = set(
            invitation.offerings.values_list(
                "subject_offering_id",
                flat=True,
            )
        )

        if not offering_ids:
            return error_response(
                "Invitation has no subject offerings.",
                409,
            )

        offerings = list(
            SubjectOffering.objects
            .select_for_update(of=("self",))
            .filter(
                pk__in=offering_ids,
                is_active=True,
                subject__school=school,
                subject__is_active=True,
                section__is_active=True,
                section__grade_level__school=school,
                section__grade_level__is_active=True,
            ).order_by("pk")
        )

        if {offering.pk for offering in offerings} != offering_ids:
            return error_response(
                "One or more offerings are unavailable.",
                409,
            )

        # Preserve existing membership records.

        membership = (
            SchoolMembership.objects
            .select_for_update()
            .filter(
                user=user,
                school=school,
            ).first()
        )

        if membership is not None:

            if membership.status not in (
                SchoolMembership.Status.ACTIVE,
                SchoolMembership.Status.PENDING,
            ):
                return error_response(
                    "Membership requires administrator review.",
                    409,
                )

        # Do not silently replace existing teachers.

        occupied_assignments = (
            TeacherAssignment.objects.filter(
                subject_offering_id__in=offering_ids,
                is_active=True,
            )
        )

        if membership is not None:

            occupied_assignments = (
                occupied_assignments.exclude(
                    membership=membership,
                )
            )

        if occupied_assignments.exists():
            return error_response(
                "An offering already has an assigned teacher.",
                409,
            )

        # Create or activate the school membership.

        if membership is None:

            membership = SchoolMembership.objects.create(
                user=user,
                school=school,
                status=SchoolMembership.Status.ACTIVE,
            )

        elif membership.status != SchoolMembership.Status.ACTIVE:

            membership.status = SchoolMembership.Status.ACTIVE

            membership.save(
                update_fields=["status"],
            )

        # Activate the authorized Teacher role.

        role_assignment, created = (
            SchoolRoleAssignment.objects.get_or_create(
                membership=membership,
                role=SchoolRoleAssignment.Role.TEACHER,
                defaults={
                    "is_active": True,
                },
            )
        )

        if not role_assignment.is_active:

            role_assignment.is_active = True

            role_assignment.save(
                update_fields=["is_active"],
            )

        # Create exact subject assignments.

        assignments = []

        for offering in offerings:

            assignment, created = (
                TeacherAssignment.objects.get_or_create(
                    membership=membership,
                    subject_offering=offering,
                    defaults={
                        "is_active": True,
                    },
                )
            )

            if not assignment.is_active:

                assignment.is_active = True

                assignment.save(
                    update_fields=["is_active"],
                )

            assignments.append({
                "assignment_id": assignment.pk,
                "subject_offering_id": offering.pk,
                "subject": offering.subject.name,
                "section": offering.section.name,
                "grade_level": (
                    offering.section.grade_level.name
                ),
            })

        # Mark the invitation as accepted.

        invitation.status = TeacherInvitation.Status.ACCEPTED
        invitation.accepted_at = timezone.now()

        invitation.save(
            update_fields=[
                "status",
                "accepted_at",
            ],
        )

        # Notify active School Administrators
        # belonging to the same school.

        notify_school_admins(
            school_id=school.pk,
            title="Teacher invitation accepted",
            message=(
                "A teacher invitation has been accepted. "
                "Review the teacher assignments in your workspace."
            ),
            category="teacher",
            related_type="TEACHER_INVITATION",
            related_id=invitation.pk,
            idempotency_key=(
                f"teacher-invitation-accepted:{invitation.pk}"
            ),
        )

    return JsonResponse({
        "message": "Teacher invitation accepted successfully.",

        "school": {
            "id": school.pk,
            "name": school.name,
        },

        "membership_id": membership.pk,
        "membership_status": membership.status,
        "role": "TEACHER",
        "assignments": assignments,
    })
