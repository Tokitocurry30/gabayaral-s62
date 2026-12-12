from django.db.models import Count, Q

from django.http import JsonResponse
from .configuration_views import page_number
from django.views.decorators.cache import never_cache
from django.db import DatabaseError

from django.views.decorators.http import require_GET

from accounts.models import PlatformRoleAssignment

from schools.models import (
    School,
    SchoolMembership,
)

from .permissions import (
    require_platform_admin,
    require_platform_developer,
    serialize_platform_user,
)

from .dashboard_service import (
    get_platform_admin_dashboard,
    get_service_health,
    get_platform_developer_dashboard,
)


# ==========================================
# PLATFORM ADMIN DASHBOARD
# ==========================================

@never_cache
@require_GET
def platform_admin_dashboard(request):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    try:
        return JsonResponse(get_platform_admin_dashboard(assignment))
    except DatabaseError:
        return JsonResponse({"error": "Platform summary unavailable."}, status=503)


@never_cache
@require_GET
def platform_service_health(request):
    assignment, error = require_platform_admin(request)
    if error is not None:
        return error
    return JsonResponse(get_service_health())


# ==========================================
# PLATFORM DEVELOPER DASHBOARD
# ==========================================

@require_GET
def platform_developer_dashboard(request):

    assignment, error = require_platform_developer(request)

    if error is not None:
        return error

    return JsonResponse(
        get_platform_developer_dashboard(assignment)
    )


# ==========================================
# PLATFORM SCHOOL DIRECTORY
# ==========================================

@require_GET
def platform_school_directory(request):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    schools = School.objects.annotate(

        total_memberships=Count(
            "memberships",
            distinct=True,
        ),

        active_memberships=Count(
            "memberships",

            filter=Q(
                memberships__status=(
                    SchoolMembership.Status.ACTIVE
                ),

                memberships__user__is_active=True,
            ),

            distinct=True,
        ),
    )

    search = request.GET.get("search", "").strip()

    status = request.GET.get("status", "ALL")

    if search:

        schools = schools.filter(

            Q(name__icontains=search)
            |
            Q(code__icontains=search)
        )

    if status == "ACTIVE":

        schools = schools.filter(
            is_active=True,
        )

    elif status == "INACTIVE":

        schools = schools.filter(
            is_active=False,
        )

    elif status != "ALL":

        return JsonResponse(
            {"error": "Invalid status."},
            status=400,
        )

    page = page_number(request)
    if page is None:
        return JsonResponse({"error": "Invalid page."}, status=400)
    return JsonResponse({
        "page": page, "page_size": 200,
        "total_schools": schools.count(),

        "schools": [

            {
                "id": school.pk,

                "name": school.name,

                "code": school.code,

                "is_active": school.is_active,

                "total_memberships": (
                    school.total_memberships
                ),

                "active_memberships": (
                    school.active_memberships
                ),

                "created_at": school.created_at.isoformat(),
            }

            for school in schools.order_by("name","pk")[(page-1)*200:page*200]
        ],
    })


# ==========================================
# PLATFORM ACCOUNT DIRECTORY
# ==========================================

@require_GET
def platform_account_directory(request):

    assignment, error = require_platform_admin(request)

    if error is not None:
        return error

    records = (
        PlatformRoleAssignment.objects
        .select_related("user")
        .order_by("user__email", "role")
    )

    role = request.GET.get("role")

    if role:

        if role not in PlatformRoleAssignment.Role.values:

            return JsonResponse(
                {"error": "Invalid platform role."},
                status=400,
            )

        records = records.filter(
            role=role,
        )

    page = page_number(request)
    if page is None:
        return JsonResponse({"error": "Invalid page."}, status=400)
    return JsonResponse({
        "page": page, "page_size": 200,
        "total_accounts": records.values(
            "user_id",
        ).distinct().count(),

        "total_role_assignments": records.count(),

        "accounts": [

            {
                **serialize_platform_user(record),

                "assignment_id": record.pk,

                "account_is_active": record.user.is_active,

                "created_at": record.created_at.isoformat(),
            }

            for record in records[(page-1)*200:page*200]
        ],
    })


# ==========================================
# CURRENT USER PLATFORM ROLES
# ==========================================

@require_GET
def current_platform_roles(request):

    if not request.user.is_authenticated:

        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    if not request.user.is_active:

        return JsonResponse(
            {"error": "Account is inactive."},
            status=403,
        )

    roles = PlatformRoleAssignment.objects.filter(
        user=request.user,
        is_active=True,
    ).values_list(
        "role",
        flat=True,
    )

    return JsonResponse({

        "user_id": request.user.pk,

        "platform_roles": list(roles),
    })