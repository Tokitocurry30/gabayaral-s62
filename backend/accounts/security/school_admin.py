"""
GabayAral School Admin Authorization

This module validates school-level access.

The membership lookup will be connected to the
approved database models later.
"""

from django.core.exceptions import PermissionDenied
import json

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_POST



def require_school_admin(user, school_id, membership=None):
    """
    Check whether a user has an approved School Admin
    role for a specific school.

    This is a temporary, fail-closed implementation.
    """

    if not user or not user.is_authenticated:
        raise PermissionDenied(
            "Authentication is required."
        )

    if not school_id:
        raise PermissionDenied(
            "A school must be selected."
        )

    # Never trust a role supplied by the frontend.
    # Membership and roles must be verified from
    # the database before granting access.

    raise PermissionDenied(
        "School Admin permission verification "
        "is not yet available."
    )
@require_POST
def invite_school_user(request):
    """
    Validate a School Admin invitation request.

    This endpoint does not create users or invitations.
    Authorization remains fail-closed until the approved
    school membership schema is implemented.
    """

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    # Do not accept an asserted role from the frontend
    # as proof of School Admin authorization.
    return JsonResponse(
        {
            "error": "School Admin authorization is not implemented."
        },
        status=403,
    )