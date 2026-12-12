
# ==========================================
# SCHOOL REGISTRATION SERIALIZER
# ==========================================

def serialize_registration(record):

    return {

        "id": record.pk,

        "requested_by": {
            "id": record.requested_by_id,
            "name": (
                record.requested_by.get_full_name()
            ),
            "email": record.requested_by.email,
        },

        "school_name": record.school_name,
        "school_code": record.school_code,

        "registration_details": (
            record.registration_details
        ),

        "status": record.status,

        "approved_school_id": (
            record.approved_school_id
        ),

        "reviewed_by_id": record.reviewed_by_id,

        "reviewed_at": (
            record.reviewed_at.isoformat()
            if record.reviewed_at
            else None
        ),

        "review_reason": record.review_reason,

        "created_at": record.created_at.isoformat(),
    }
