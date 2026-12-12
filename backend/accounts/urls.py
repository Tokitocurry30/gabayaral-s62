from django.urls import path

from .views import (
    csrf_token,
    login_user,
    logout_user,
    current_user,
    list_schools,
    select_school,
    school_admin_dashboard,
    invite_school_user,
    school_admin_users,
)

from schools.invitation_views import (
    teacher_invitations,
    revoke_teacher_invitation,
)

from schools.invitation_acceptance import (
    accept_teacher_invitation,
)

from schools.membership_views import (
    update_membership_status,
)

from schools.admin_overview import (
    school_admin_overview,
)

from django.urls import path
from .registration_views import register_user

from .verification_views import (
    verify_email,
    resend_verification,
)

from .student_profile_views import (
    student_profile,
    student_change_password,
)

from .parent_profile_views import (
    parent_profile,
    parent_change_password,
)


app_name = "accounts"


urlpatterns = [

    # Authentication
    path(
        "csrf/",
        csrf_token,
        name="csrf",
    ),

    path(
        "login/",
        login_user,
        name="login",
    ),

    path(
        "logout/",
        logout_user,
        name="logout",
    ),

    path(
        "me/",
        current_user,
        name="current_user",
    ),

    # School membership
    path(
        "schools/",
        list_schools,
        name="list_schools",
    ),

    path(
        "select-school/",
        select_school,
        name="select_school",
    ),

    # School Admin dashboard
    path(
        "school-admin/dashboard/",
        school_admin_dashboard,
        name="school_admin_dashboard",
    ),

    # School Admin user management
    path(
        "school-admin/users/",
        school_admin_users,
        name="school_admin_users",
    ),

    path(
        "school-admin/users/invite/",
        invite_school_user,
        name="invite_school_user",
    ),

    path(
        "school-admin/teacher-invitations/",
        teacher_invitations,
        name="teacher_invitations",
    ),

    path(
        "school-admin/teacher-invitations/<int:invitation_id>/revoke/",
        revoke_teacher_invitation,
        name="revoke_teacher_invitation",
    ),

    path(
        "teacher-invitations/accept/",
        accept_teacher_invitation,
        name="accept_teacher_invitation",
    ),

     path(
        "school-admin/memberships/<int:membership_id>/status/",
        update_membership_status,
        name="update_membership_status",
    ),

    path(
        "school-admin/overview/",
        school_admin_overview,
        name="school_admin_overview",
    ),

     path(
        "register/",
        register_user,
        name="register",
    ),

    path(
    "verify-email/",
    verify_email,
    name="verify_email",
),

    path(
    "resend-verification/",
    resend_verification,
    name="resend_verification",
),

      path(
        "student/profile/",
        student_profile,
    ),
    path(
        "student/change-password/",
        student_change_password,
    ),

     path(
        "parent/profile/",
        parent_profile,
    ),
    path(
        "parent/change-password/",
        parent_change_password,
    ),

]
from schools import admin_workspace
urlpatterns += [
    path("school-admin/profile/", admin_workspace.profile),
    path("school-admin/replace-teacher/", admin_workspace.change_assignment, {"kind": "teacher"}),
    path("school-admin/edit-offering/", admin_workspace.change_assignment, {"kind": "offering"}),
]

from . import recovery_views
urlpatterns += [
    path("forgot-password/", recovery_views.forgot_password, name="forgot_password"),
    path("reset-password/", recovery_views.reset_password, name="reset_password"),
]
urlpatterns += [path("account/" + action + "/", recovery_views.manage_account, {"action": action})
                for action in ("profile", "password", "request-email", "confirm-email")]
