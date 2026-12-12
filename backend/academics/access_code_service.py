import hashlib
import secrets

from django.utils import timezone


def generate_access_code():

    return secrets.token_urlsafe(18)


def hash_access_code(code):

    return hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()


def serialize_access_code(record):

    now = timezone.now()

    if record.revoked_at:
        status = "REVOKED"

    elif record.expires_at <= now:
        status = "EXPIRED"

    elif record.is_active:
        status = "ACTIVE"

    else:
        status = "INACTIVE"

    return {
        "id": record.pk,
        "school_id": record.school_id,
        "code_type": record.code_type,

        "subject_offering_id": (
            record.subject_offering_id
        ),

        "section_id": record.section_id,

        "subject": (
            record.subject_offering.subject.name
            if record.subject_offering else None
        ),

        "section": (
            record.subject_offering.section.name
            if record.subject_offering
            else record.section.name
            if record.section else None
        ),

        "status": status,

        "is_active": status == "ACTIVE",

        "created_at": record.created_at.isoformat(),

        "expires_at": record.expires_at.isoformat(),

        "revoked_at": (
            record.revoked_at.isoformat()
            if record.revoked_at else None
        ),

        "revocation_reason": (
            record.revocation_reason
        ),
    }