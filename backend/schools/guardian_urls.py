from django.urls import path

from .guardian_views import (
    parent_connection_requests,
    parent_children,
)

from .guardian_verification_views import (
    teacher_guardian_requests,
    teacher_review_guardian,
    referred_guardian_requests,
    admin_review_referred_guardian,
    revoke_guardian_connection,
)


# Allow parents to view their requests,
# but require a section code to create new ones.

from django.views.decorators.http import require_GET


urlpatterns = [

    path(
        "parent/connection-requests/",
        require_GET(parent_connection_requests),
        name="parent_connection_requests",
    ),

    path(
        "parent/children/",
        parent_children,
        name="parent_children",
    ),

    path(
        "teacher/connection-requests/",
        teacher_guardian_requests,
        name="teacher_guardian_requests",
    ),

    path(
        "teacher/connection-requests/<int:request_id>/review/",
        teacher_review_guardian,
        name="teacher_review_guardian",
    ),

    path(
        "admin/connection-requests/",
        referred_guardian_requests,
        name="admin_guardian_requests",
    ),

    path(
        "admin/connection-requests/<int:request_id>/review/",
        admin_review_referred_guardian,
        name="admin_review_guardian_request",
    ),

    path(
        "admin/connections/<int:link_id>/revoke/",
        revoke_guardian_connection,
        name="revoke_guardian_connection",
    ),
]