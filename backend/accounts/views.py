import json

from accounts.services.legacy_verification import confirm_or_challenge
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_protect
from django.core.paginator import Paginator

from accounts.services.user_management import (
    get_school_users,
    serialize_school_user,
)

from schools.models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def read_json(request):
    try:
        data = json.loads(request.body)

        if isinstance(data, dict):
            return data

    except (json.JSONDecodeError, UnicodeDecodeError):
        pass

    return None


def active_memberships(user):
    return SchoolMembership.objects.filter(
        user=user,
        status=SchoolMembership.Status.ACTIVE,
        school__is_active=True,
    )


def get_school_admin_membership(request):

    school_id = request.session.get("active_school_id")

    if not school_id:
        return None

    return active_memberships(request.user).filter(
        school_id=school_id,
        role_assignments__role=(
            SchoolRoleAssignment.Role.SCHOOL_ADMIN
        ),
        role_assignments__is_active=True,
    ).first()


# ==========================================
# CSRF TOKEN
# ==========================================

@require_GET
def csrf_token(request):

    return JsonResponse({
        "csrfToken": get_token(request),
    })


# ==========================================
# EMAIL LOGIN
# ==========================================

@require_POST
@csrf_protect
def login_user(request):

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    email = data.get("email")
    password = data.get("password")

    if (
        not isinstance(email, str)
        or not isinstance(password, str)
        or not email.strip()
        or not password
    ):
        return JsonResponse(
            {"error": "Email and password are required."},
            status=400,
        )

    user = authenticate(
        request,
        email=email.strip().lower(),
        password=password,
    )

    if user is None:
        return JsonResponse(
            {"error": "Invalid email or password."},
            status=401,
        )

    if not user.is_email_verified:
        response = confirm_or_challenge(user,password,data.get("verification_code"))
        if response is not None:
            return response
    login(request, user)

    request.session.pop("active_school_id", None)

    return JsonResponse({
        "message": "Login successful.",
        "user": {
            "id": user.pk,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        },
    })


# ==========================================
# CURRENT USER
# ==========================================

@require_GET
def current_user(request):
    from assessments.submission_storage import private_uploads_available

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    user = request.user

    return JsonResponse({
        "authenticated": True,
        "private_uploads_available": private_uploads_available(),
        "user": {
            "id": user.pk,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        },
        "active_school_id": request.session.get(
            "active_school_id"
        ),
    })


# ==========================================
# LOGOUT
# ==========================================

@require_POST
@csrf_protect
def logout_user(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    logout(request)

    return JsonResponse({
        "message": "Logout successful.",
    })


# ==========================================
# AVAILABLE SCHOOLS
# ==========================================

@require_GET
def list_schools(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    memberships = active_memberships(
        request.user
    ).select_related("school")

    schools = []

    for membership in memberships:

        roles = list(
            membership.role_assignments.filter(
                is_active=True,
            ).values_list("role", flat=True)
        )

        schools.append({
            "id": membership.school.pk,
            "name": membership.school.name,
            "code": membership.school.code,
            "roles": roles,
        })

    return JsonResponse({
        "schools": schools,
    })


# ==========================================
# SELECT ACTIVE SCHOOL
# ==========================================

@require_POST
@csrf_protect
def select_school(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    school_id = data.get("school_id")

    if type(school_id) is not int or school_id <= 0:
        return JsonResponse(
            {"error": "Invalid school ID."},
            status=400,
        )

    membership = active_memberships(
        request.user
    ).filter(
        school_id=school_id,
    ).first()

    if membership is None:
        return JsonResponse(
            {"error": "School access denied."},
            status=403,
        )

    roles = list(
        membership.role_assignments.filter(
            is_active=True,
        ).values_list("role", flat=True)
    )

    if not roles:
        return JsonResponse(
            {"error": "No active school role."},
            status=403,
        )

    request.session["active_school_id"] = school_id

    return JsonResponse({
        "message": "School selected successfully.",
        "school_id": school_id,
        "roles": roles,
    })


# ==========================================
# SCHOOL ADMIN DASHBOARD
# ==========================================

@require_GET
def school_admin_dashboard(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    membership = get_school_admin_membership(request)

    if membership is None:
        return JsonResponse(
            {"error": "School Admin access denied."},
            status=403,
        )

    school = membership.school

    members = SchoolMembership.objects.filter(
        school=school,
        status=SchoolMembership.Status.ACTIVE,
        user__is_active=True,
    )

    def count_role(role):
        return members.filter(
            role_assignments__role=role,
            role_assignments__is_active=True,
        ).distinct().count()

    return JsonResponse({
        "school": {
            "id": school.pk,
            "name": school.name,
            "code": school.code,
        },
        "statistics": {
            "total_members": members.count(),
            "total_teachers": count_role(
                SchoolRoleAssignment.Role.TEACHER
            ),
            "total_students": count_role(
                SchoolRoleAssignment.Role.STUDENT
            ),
            "total_parents": count_role(
                SchoolRoleAssignment.Role.PARENT
            ),
            "total_admins": count_role(
                SchoolRoleAssignment.Role.SCHOOL_ADMIN
            ),
        },
    })


# ==========================================
# SCHOOL USER INVITATION
# ==========================================

@require_POST
@csrf_protect
def invite_school_user(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    if get_school_admin_membership(request) is None:
        return JsonResponse(
            {"error": "School Admin access denied."},
            status=403,
        )

    return JsonResponse(
        {"error": "Invitation workflow is not implemented yet."},
        status=501,
    )

# ==========================================
# SCHOOL ADMIN - USER MANAGEMENT
# ==========================================

@require_GET
def school_admin_users(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    membership = get_school_admin_membership(request)

    if membership is None:
        return JsonResponse(
            {"error": "School Admin access denied."},
            status=403,
        )

    search = request.GET.get("search", "").strip()

    role = request.GET.get("role", "").strip().upper()

    status = request.GET.get(
        "status", ""
    ).strip().upper()

    # Validate role filter
    if role and role not in SchoolRoleAssignment.Role.values:
        return JsonResponse(
            {"error": "Invalid role filter."},
            status=400,
        )

    # Validate membership status
    if status and status not in SchoolMembership.Status.values:
        return JsonResponse(
            {"error": "Invalid membership status."},
            status=400,
        )

    # Validate pagination
    try:
        page = int(request.GET.get("page", 1))
        page_size = int(request.GET.get("page_size", 20))

        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError

    except ValueError:
        return JsonResponse(
            {"error": "Invalid pagination parameters."},
            status=400,
        )

    # Retrieve users from the authorized school
    queryset = get_school_users(
        school_id=membership.school_id,
        search=search,
        role=role,
        status=status,
    )

    paginator = Paginator(queryset, page_size)

    if page > paginator.num_pages:
        return JsonResponse(
            {"error": "Page does not exist."},
            status=404,
        )

    page_obj = paginator.page(page)

    users = [
        serialize_school_user(member)
        for member in page_obj.object_list
    ]

    return JsonResponse({
        "school": {
            "id": membership.school_id,
            "name": membership.school.name,
        },
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_users": paginator.count,
            "total_pages": paginator.num_pages,
            "has_next": page_obj.has_next(),
            "has_previous": page_obj.has_previous(),
        },
        "users": users,
    })