from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import (
    require_http_methods,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from academics.models import SubjectOffering
from academics.views import valid_id

from academics.enrollment_views import (
    get_role_membership,
)

from .models import (
    School,
    SchoolRoleAssignment,
    TeacherInvitation,
    TeacherInvitationOffering,
)

from .invitation_service import (
    generate_invitation_token,
    hash_invitation_token,
    expire_invitations,
    serialize_invitation,
)


# ==========================================
# ADMIN - LIST AND CREATE INVITATIONS
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def teacher_invitations(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    school_id = membership.school_id

    if request.method == "GET":

        expire_invitations(school_id)

        invitations = TeacherInvitation.objects.filter(
            school_id=school_id,
        ).select_related(
            "invited_by__user",
        )

        status = request.GET.get("status")

        if status:

            if status not in TeacherInvitation.Status.values:
                return JsonResponse(
                    {"error": "Invalid invitation status."},
                    status=400,
                )

            invitations = invitations.filter(
                status=status,
            )

        search = request.GET.get("search", "").strip()

        if search:
            invitations = invitations.filter(
                email__icontains=search,
            )

        return JsonResponse({
            "total_invitations": invitations.count(),

            "invitations": [
                serialize_invitation(invitation)
                for invitation in invitations[:100]
            ],
        })

    data = read_json(request)

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    send_email = data.get("send_email", False)
    if type(send_email) is not bool:
        return JsonResponse({"error": "Invalid email delivery option."}, status=400)
    email = data.get("email")
    offering_ids = data.get("subject_offering_ids")

    if not isinstance(email, str):
        return JsonResponse(
            {"error": "Valid email is required."},
            status=400,
        )

    email = email.strip().lower()

    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse(
            {"error": "Invalid email address."},
            status=400,
        )

    if len(email) > 254:
        return JsonResponse(
            {"error": "Email address is too long."},
            status=400,
        )

    if (
        not isinstance(offering_ids, list)
        or not offering_ids
        or len(offering_ids) > 100
        or not all(valid_id(value) for value in offering_ids)
    ):
        return JsonResponse(
            {"error": "Valid subject offerings are required."},
            status=400,
        )

    offering_ids = set(offering_ids)

    with transaction.atomic():

        # Serialize invitation creation within this school.

        school = School.objects.select_for_update().filter(
            pk=school_id,
            is_active=True,
        ).first()

        if school is None:
            return JsonResponse(
                {"error": "School is unavailable."},
                status=403,
            )

        expire_invitations(school_id)

        offerings = SubjectOffering.objects.filter(
            pk__in=offering_ids,
            is_active=True,
            subject__school_id=school_id,
            subject__is_active=True,
            section__is_active=True,
            section__grade_level__school_id=school_id,
            section__grade_level__is_active=True,
        )

        authorized_ids = set(
            offerings.values_list("pk", flat=True)
        )

        if offering_ids != authorized_ids:
            return JsonResponse(
                {"error": "Invalid or unauthorized offerings."},
                status=403,
            )

        if TeacherInvitation.objects.filter(
            school_id=school_id,
            email=email,
            status=TeacherInvitation.Status.PENDING,
        ).exists():

            return JsonResponse(
                {"error": "A pending invitation already exists."},
                status=409,
            )

        token = generate_invitation_token()

        invitation = TeacherInvitation.objects.create(
            school_id=school_id,
            invited_by=membership,
            email=email,
            token_hash=hash_invitation_token(token),
            expires_at=timezone.now() + timedelta(days=7),
        )

        TeacherInvitationOffering.objects.bulk_create([
            TeacherInvitationOffering(
                invitation=invitation,
                subject_offering_id=offering_id,
            )
            for offering_id in offering_ids
        ])

        delivery = "manual"
        if send_email:
            delivery = "queued"

            def deliver():
                nonlocal delivery
                try:
                    sent = send_mail(
                        "GabayAral teacher invitation",
                        f"You have been invited to teach at {school.name}. "
                        f"Sign in with this email address and enter this single-use invitation code: {token}",
                        settings.DEFAULT_FROM_EMAIL,
                        [invitation.email],
                    )
                    delivery = "submitted" if sent == 1 else "failed"
                except Exception:
                    # The invitation is already committed. Preserve the manual handoff.
                    delivery = "failed"

            transaction.on_commit(deliver)

    return JsonResponse({
        "email_delivery": delivery,
        "message": "Teacher invitation created successfully.",
        "invitation": serialize_invitation(invitation),
        "invitation_code": token,
    }, status=201)


# ==========================================
# ADMIN - REVOKE INVITATION
# ==========================================

@require_POST
@csrf_protect
def revoke_teacher_invitation(request, invitation_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    if not valid_id(invitation_id):
        return JsonResponse(
            {"error": "Invalid invitation ID."},
            status=400,
        )

    data = read_json(request)

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    reason = data.get("reason")

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 2000
    ):
        return JsonResponse(
            {"error": "Valid revocation reason is required."},
            status=400,
        )

    with transaction.atomic():

        invitation = (
            TeacherInvitation.objects
            .select_for_update()
            .filter(
                pk=invitation_id,
                school_id=membership.school_id,
            ).first()
        )

        if invitation is None:
            return JsonResponse(
                {"error": "Invitation not found."},
                status=404,
            )

        if invitation.status != TeacherInvitation.Status.PENDING:
            return JsonResponse(
                {"error": "Invitation is no longer pending."},
                status=409,
            )

        if invitation.expires_at <= timezone.now():

            invitation.status = TeacherInvitation.Status.EXPIRED

            invitation.save(
                update_fields=["status"],
            )

            return JsonResponse(
                {"error": "Invitation has expired."},
                status=409,
            )

        invitation.status = TeacherInvitation.Status.REVOKED
        invitation.revoked_at = timezone.now()
        invitation.revoked_by = membership
        invitation.revocation_reason = reason.strip()

        invitation.save(
            update_fields=[
                "status",
                "revoked_at",
                "revoked_by",
                "revocation_reason",
            ]
        )

    return JsonResponse({
        "message": "Invitation revoked successfully.",
        "invitation": serialize_invitation(invitation),
    })