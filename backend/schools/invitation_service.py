import hashlib
import secrets

from django.utils import timezone

from .models import TeacherInvitation


# ==========================================
# INVITATION TOKEN GENERATION
# ==========================================

def generate_invitation_token():

    return secrets.token_urlsafe(32)


def hash_invitation_token(token):

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# ==========================================
# UPDATE EXPIRED INVITATIONS
# ==========================================

def expire_invitations(school_id):

    return TeacherInvitation.objects.filter(
        school_id=school_id,
        status=TeacherInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(
        status=TeacherInvitation.Status.EXPIRED,
    )


# ==========================================
# SERIALIZE INVITATION
# ==========================================

def serialize_invitation(invitation):

    offerings = invitation.offerings.select_related(
        "subject_offering__subject",
        "subject_offering__section__grade_level",
    )

    return {
        "id": invitation.pk,
        "email": invitation.email,
        "school_id": invitation.school_id,
        "status": invitation.status,

        "invited_by": (
            invitation.invited_by.user.get_full_name()
            or invitation.invited_by.user.email
        ),

        "created_at": invitation.created_at.isoformat(),
        "expires_at": invitation.expires_at.isoformat(),

        "accepted_at": (
            invitation.accepted_at.isoformat()
            if invitation.accepted_at else None
        ),

        "revoked_at": (
            invitation.revoked_at.isoformat()
            if invitation.revoked_at else None
        ),

        "revocation_reason": invitation.revocation_reason,

        "offerings": [
            {
                "subject_offering_id": (
                    target.subject_offering_id
                ),
                "subject": (
                    target.subject_offering.subject.name
                ),
                "section": (
                    target.subject_offering.section.name
                ),
                "grade_level": (
                    target.subject_offering
                    .section.grade_level.name
                ),
            }
            for target in offerings
        ],
    }