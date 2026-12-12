from django.views.decorators.cache import never_cache
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from schools.models import SchoolRoleAssignment

from academics.enrollment_views import (
    get_role_membership,
)

from .services import (
    get_teacher_dashboard,
    get_student_dashboard,
)


# ==========================================
# TEACHER DASHBOARD
# ==========================================

@require_GET
def teacher_dashboard(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    data = get_teacher_dashboard(membership)

    return JsonResponse(data)


# ==========================================
# STUDENT DASHBOARD
# ==========================================

@never_cache
@require_GET
def student_dashboard(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    data = get_student_dashboard(membership)

    return JsonResponse(data)