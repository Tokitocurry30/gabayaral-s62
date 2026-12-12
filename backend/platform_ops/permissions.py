from django.http import JsonResponse

from accounts.models import PlatformRoleAssignment


def get_platform_role(request, role):

    if not request.user.is_authenticated:

        return None, JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    if not request.user.is_active:

        return None, JsonResponse(
            {"error": "Account is inactive."},
            status=403,
        )

    assignment = (
        PlatformRoleAssignment.objects.filter(
            user=request.user,
            user__is_active=True,
            role=role,
            is_active=True,
        ).first()
    )

    if assignment is None:

        return None, JsonResponse(
            {"error": "Platform access denied."},
            status=403,
        )

    return assignment, None


def require_platform_admin(request):

    return get_platform_role(
        request,
        PlatformRoleAssignment.Role.PLATFORM_ADMIN,
    )


def require_platform_developer(request):

    return get_platform_role(
        request,
        PlatformRoleAssignment.Role.PLATFORM_DEVELOPER,
    )


def serialize_platform_user(assignment):

    user = assignment.user

    return {
        "id": user.pk,

        "name": (
            user.get_full_name()
            or user.email
        ),

        "email": user.email,

        "role": assignment.role,
        "is_senior": assignment.is_senior,

        "is_active": assignment.is_active,
    }

def require_senior_platform_admin(request):
    assignment, error = require_platform_admin(request)
    if error is not None:
        return None, error
    if not assignment.is_senior:
        return None, JsonResponse(
            {"error": "Senior Platform Administrator authority required."}, status=403
        )
    return assignment, None
