from django.urls import path

from .views import (
    teacher_announcements,
    student_announcement_feed,
    mark_announcement_read,
)

from .parent_views import (
    parent_child_dashboard,
    acknowledge_announcement,
    teacher_acknowledgments,
)

from .notification_views import (
    notification_list,
    unread_notification_count,
    mark_notification_read,
    mark_all_notifications_read,
)

from .views import student_announcement_detail
from .calendar_views import student_academic_calendar

from .personal_calendar_views import (
    teacher_private_calendar,
    create_personal_event,
    personal_event_detail,
)

from . import teacher_notification_views as tnv
from .child_progress_views import parent_child_offerings

from .parent_views import (
    parent_child_announcements,
    parent_announcement_detail,
    parent_acknowledgment_history,
)

from .parent_grade_views import parent_child_grades

from .parent_calendar_views import (
    parent_child_activities,
    parent_child_calendar,
)

from . import parent_notification_views as pnv


from .school_admin_notification_views import (
    school_admin_notification_list,
    school_admin_unread_notification_count,
    mark_school_admin_notification_read,
    mark_all_school_admin_notifications_read,
)


app_name = "communications"


urlpatterns = [
    path("teacher/calendar/", teacher_private_calendar),
    path("teacher/calendar/personal/", create_personal_event, {"role": "TEACHER"}),
    path("teacher/calendar/personal/<int:event_id>/", personal_event_detail, {"role": "TEACHER"}),

    path(
        "teacher/announcements/",
        teacher_announcements,
        name="teacher_announcements",
    ),

    path(
        "student/announcements/",
        student_announcement_feed,
        name="student_announcement_feed",
    ),

    path(
        "student/announcements/<int:version_id>/read/",
        mark_announcement_read,
        name="mark_announcement_read",
    ),


    path(
    "parent/children/<int:link_id>/dashboard/",
    parent_child_dashboard,
    name="parent_child_dashboard",
),

path(
    "parent/children/<int:link_id>/announcements/<int:version_id>/acknowledge/",
    acknowledge_announcement,
    name="acknowledge_announcement",
),

path(
    "teacher/announcements/<int:version_id>/acknowledgments/",
    teacher_acknowledgments,
    name="teacher_acknowledgments",
),

    path(
        "notifications/",
        notification_list,
        name="notification_list",
    ),

    path(
        "notifications/unread-count/",
        unread_notification_count,
        name="unread_notification_count",
    ),

    path(
        "notifications/read-all/",
        mark_all_notifications_read,
        name="mark_all_notifications_read",
    ),

    path(
        "notifications/<int:notification_id>/read/",
        mark_notification_read,
        name="mark_notification_read",
    ),

     path(
        "student/announcements/<int:version_id>/",
        student_announcement_detail,
    ),

    path(
        "student/calendar/",
        student_academic_calendar,
    ),

    path(
        "student/calendar/personal/",
        create_personal_event,
    ),
    
    path(
        "student/calendar/personal/<int:event_id>/",
        personal_event_detail,
    ),

    path(
        "teacher/notifications/",
        tnv.notification_list,
    ),
    path(
        "teacher/notifications/unread-count/",
        tnv.unread_notification_count,
    ),
    path(
        "teacher/notifications/read-all/",
        tnv.mark_all_notifications_read,
    ),
    path(
        "teacher/notifications/<int:notification_id>/read/",
        tnv.mark_notification_read,
    ),

     path(
        "parent/children/<int:link_id>/offerings/",
        parent_child_offerings,
        name="parent_child_offerings",
    ),

     path(
        "parent/children/<int:link_id>/announcements/",
        parent_child_announcements,
    ),
    path(
        "parent/children/<int:link_id>/announcements/<int:version_id>/",
        parent_announcement_detail,
    ),
    path(
        "parent/children/<int:link_id>/acknowledgments/",
        parent_acknowledgment_history,
    ),

     path(
        "parent/children/<int:link_id>/grades/",
        parent_child_grades,
        name="parent_child_grades",
    ),

     path(
        "parent/children/<int:link_id>/activities/",
        parent_child_activities,
    ),
    path(
        "parent/children/<int:link_id>/calendar/",
        parent_child_calendar,
    ),

     path(
        "parent/notifications/",
        pnv.notification_list,
    ),
    path(
        "parent/notifications/unread-count/",
        pnv.unread_notification_count,
    ),
    path(
        "parent/notifications/read-all/",
        pnv.mark_all_notifications_read,
    ),
    path(
        "parent/notifications/<int:notification_id>/read/",
        pnv.mark_notification_read,
    ),


    # ==========================================
    # SCHOOL ADMIN NOTIFICATIONS
    # ==========================================

    path(
        "school-admin/notifications/",
        school_admin_notification_list,
        name="school_admin_notification_list",
    ),

    path(
        "school-admin/notifications/unread-count/",
        school_admin_unread_notification_count,
        name="school_admin_unread_notification_count",
    ),

    path(
        "school-admin/notifications/read-all/",
        mark_all_school_admin_notifications_read,
        name="mark_all_school_admin_notifications_read",
    ),

    path(
        "school-admin/notifications/<int:notification_id>/read/",
        mark_school_admin_notification_read,
        name="mark_school_admin_notification_read",
    ),
    
]
from . import school_bulletins

urlpatterns += [
    path("school-admin/bulletins/", school_bulletins.school_bulletins),
    path("student/bulletins/", school_bulletins.student_bulletins),
    path("student/bulletins/<int:bulletin_id>/read/", school_bulletins.read_bulletin),
]

urlpatterns += [path("parent/bulletins/", school_bulletins.guardian_bulletins)]
