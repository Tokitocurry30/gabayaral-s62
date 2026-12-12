
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
    GuardianConnectionRequest,
    GuardianStudentLink,
)

from .models import (
    AccessCode,
    StudentSectionEnrollment,
    StudentEnrollment,
)

from .views import valid_id
from .access_code_service import hash_access_code
from .access_code_views import valid_target


User = get_user_model()


# ==========================================
# ERROR RESPONSE
# ==========================================

def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# FIND AND VALIDATE ACCESS CODE
# ==========================================

def find_code(raw_code, code_type):

    code_hash = hash_access_code(raw_code)

    reference = AccessCode.objects.filter(
        code_hash=code_hash,
        code_type=code_type,
    ).values("school_id").first()

    if reference is None:
        return None

    school = School.objects.select_for_update().filter(
        pk=reference["school_id"],
        is_active=True,
    ).first()

    if school is None:
        return None

    return (
        AccessCode.objects
        .select_for_update(of=("self",))
        .filter(
            code_hash=code_hash,
            code_type=code_type,
            school=school,
            is_active=True,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).first()
    )


# ==========================================
# EXISTING ACTIVE MEMBERSHIP
# ==========================================

def active_membership(user, school, role):

    return (
        SchoolMembership.objects
        .select_for_update(of=("self",))
        .filter(
            user=user,
            school=school,
            status=SchoolMembership.Status.ACTIVE,
            user__is_active=True,
            role_assignments__role=role,
            role_assignments__is_active=True,
        ).first()
    )


# ==========================================
# FIRST-TIME SCHOOL ONBOARDING
# ==========================================

def onboarding_membership(user, school, role):

    # Only Student and Parent roles may be
    # provisioned through access codes.

    if role not in (
        SchoolRoleAssignment.Role.STUDENT,
        SchoolRoleAssignment.Role.PARENT,
    ):
        return None, False

    user = User.objects.select_for_update().get(
        pk=user.pk,
    )

    if not user.is_active:
        return None, False

    membership = (
        SchoolMembership.objects
        .select_for_update()
        .filter(
            user=user,
            school=school,
        ).first()
    )

    # Preserve existing authorized memberships.

    if membership is not None:

        if membership.status != SchoolMembership.Status.ACTIVE:
            return None, False

        authorized = SchoolRoleAssignment.objects.filter(
            membership=membership,
            role=role,
            is_active=True,
        ).exists()

        if not authorized:
            return None, False

        return membership, False

    # New school memberships require verified email.

    if (
        not user.is_email_verified
        or user.registration_pending
    ):
        return None, False

    membership = SchoolMembership.objects.create(
        user=user,
        school=school,
        status=SchoolMembership.Status.ACTIVE,
    )

    SchoolRoleAssignment.objects.create(
        membership=membership,
        role=role,
        is_active=True,
    )

    return membership, True


# ==========================================
# STUDENT - JOIN EXACT SUBJECT OFFERING
# ==========================================

@require_POST
@csrf_protect
def redeem_student_code(request):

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

    raw_code = data.get("access_code")

    if (
        not isinstance(raw_code, str)
        or not raw_code.strip()
        or len(raw_code) > 200
    ):
        return error_response("Invalid access code.")

    with transaction.atomic():

        record = find_code(
            raw_code.strip(),
            AccessCode.CodeType.STUDENT,
        )

        if record is None or not valid_target(record):

            return error_response(
                "Invalid or unavailable access code.",
                404,
            )

        offering = record.subject_offering

        # Ensure that the subject offering belongs
        # to the exact school identified by the code.

        if (
            offering.subject.school_id != record.school_id
            or offering.section.grade_level.school_id
            != record.school_id
        ):
            return error_response(
                "Invalid or unavailable access code.",
                404,
            )

        # Reuse an existing authorized membership
        # or provision a first-time student membership.

        membership, membership_created = (
            onboarding_membership(
                request.user,
                record.school,
                SchoolRoleAssignment.Role.STUDENT,
            )
        )

        if membership is None:

            return error_response(
                "An authorized student membership "
                "or verified account is required.",
                403,
            )

        # Create the exact section placement for
        # a newly onboarded student.

        if membership_created:

            placement = StudentSectionEnrollment.objects.create(
                membership=membership,
                section_id=offering.section_id,
                is_active=True,
            )

        else:

            placement = (
                StudentSectionEnrollment.objects
                .select_for_update()
                .filter(
                    membership=membership,
                    section_id=offering.section_id,
                    is_active=True,
                ).first()
            )

            if placement is None:

                return error_response(
                    "Official section placement is required.",
                    409,
                )

        # Enroll the student in the exact subject offering.

        enrollment, created = (
            StudentEnrollment.objects.get_or_create(
                section_enrollment=placement,
                subject_offering=offering,
                defaults={
                    "is_active": True,
                },
            )
        )

        # Never automatically restore archived enrollments.

        if not enrollment.is_active:

            transaction.set_rollback(True)

            return error_response(
                "Previous enrollment requires "
                "administrator review.",
                409,
            )

    return JsonResponse({

        "message": (
            "Subject joined successfully."
            if created
            else "Already enrolled in this subject."
        ),

        "school_id": record.school_id,
        "membership_id": membership.pk,
        "membership_created": membership_created,
        "enrollment_id": enrollment.pk,
        "subject_offering_id": offering.pk,
        "subject": offering.subject.name,
        "section": offering.section.name,
        "created": created,

    }, status=201 if created else 200)


# ==========================================
# PARENT - REQUEST GUARDIAN CONNECTION
# ==========================================

@require_POST
@csrf_protect
def redeem_parent_code(request):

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

    raw_code = data.get("access_code")
    placement_id = data.get("section_enrollment_id")
    relationship = data.get("relationship")

    if (
        not isinstance(raw_code, str)
        or not raw_code.strip()
        or len(raw_code) > 200
    ):
        return error_response("Invalid access code.")

    if not valid_id(placement_id):
        return error_response("Invalid student reference.")

    if (
        not isinstance(relationship, str)
        or not relationship.strip()
        or len(relationship.strip()) > 50
    ):
        return error_response(
            "Valid relationship is required."
        )

    # Generic response prevents direct disclosure
    # of student and guardian relationship records.

    generic_response = {
        "message": (
            "Connection request received for verification."
        )
    }

    with transaction.atomic():

        record = find_code(
            raw_code.strip(),
            AccessCode.CodeType.PARENT,
        )

        if record is None or not valid_target(record):

            return error_response(
                "Invalid or unavailable access code.",
                404,
            )

        # Ensure the section belongs to the exact school.

        if (
            record.section.grade_level.school_id
            != record.school_id
        ):
            return error_response(
                "Invalid or unavailable access code.",
                404,
            )

        # Validate the exact student placement before
        # creating a new parent membership.

        placement = (
            StudentSectionEnrollment.objects
            .select_for_update(of=("self",))
            .filter(
                pk=placement_id,
                section_id=record.section_id,
                is_active=True,
                membership__school_id=record.school_id,
                membership__status=(
                    SchoolMembership.Status.ACTIVE
                ),
                membership__user__is_active=True,
                membership__role_assignments__role=(
                    SchoolRoleAssignment.Role.STUDENT
                ),
                membership__role_assignments__is_active=True,
            ).exclude(
                membership__user=request.user,
            ).first()
        )

        if placement is None:

            return JsonResponse(
                generic_response,
                status=202,
            )

        # Reuse an existing authorized parent membership
        # or create a first-time parent membership.

        guardian, membership_created = (
            onboarding_membership(
                request.user,
                record.school,
                SchoolRoleAssignment.Role.PARENT,
            )
        )

        if guardian is None:

            return JsonResponse(
                generic_response,
                status=202,
            )

        # Prevent duplicate approved guardian connections.

        existing_link = GuardianStudentLink.objects.filter(
            guardian=guardian,
            section_enrollment=placement,
            is_active=True,
        ).exists()

        if existing_link:

            return JsonResponse(
                generic_response,
                status=202,
            )

        # Create a pending request only.
        # Child records remain inaccessible until approval.

        GuardianConnectionRequest.objects.get_or_create(
            guardian=guardian,
            section_enrollment=placement,
            status=GuardianConnectionRequest.Status.PENDING,
            defaults={
                "relationship": relationship.strip(),
            },
        )

    return JsonResponse(
        generic_response,
        status=202,
    )
