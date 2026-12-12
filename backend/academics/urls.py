from django.urls import path

from .views import (
    teacher_management_history,
    grade_levels,
    sections,
    subjects,
    subject_offerings,
    teacher_assignments,
    teacher_my_classes,
)

from .enrollment_views import (
    section_enrollments,
    subject_enrollments,
    teacher_class_roster,
    student_my_subjects,
)

from .access_code_views import (
    manage_access_codes,
    change_access_code,
)

from .access_code_redemption import (
    redeem_student_code,
    redeem_parent_code,
)

from .management_views import (
    management_records,
    manage_academic_record,
    management_history,
)

from .copy_subject_views import copy_subjects


app_name = "academics"


urlpatterns = [
    path("teacher/activity-history/", teacher_management_history),

    # Academic structure

    path(
        "grade-levels/",
        grade_levels,
        name="grade_levels",
    ),

    path(
        "sections/",
        sections,
        name="sections",
    ),

    path(
        "subjects/",
        subjects,
        name="subjects",
    ),

    path(
        "subject-offerings/",
        subject_offerings,
        name="subject_offerings",
    ),

    # Teacher assignments

    path(
        "teacher-assignments/",
        teacher_assignments,
        name="teacher_assignments",
    ),

    path(
        "teacher/my-classes/",
        teacher_my_classes,
        name="teacher_my_classes",
    ),

    # Student enrollments

    path(
        "section-enrollments/",
        section_enrollments,
        name="section_enrollments",
    ),

    path(
        "subject-enrollments/",
        subject_enrollments,
        name="subject_enrollments",
    ),

    # Teacher class roster

    path(
        "teacher/classes/<int:offering_id>/students/",
        teacher_class_roster,
        name="teacher_class_roster",
    ),

    # Student portal

    path(
        "student/my-subjects/",
        student_my_subjects,
        name="student_my_subjects",
    ),

     path(
        "access-codes/",
        manage_access_codes,
        name="manage_access_codes",
    ),

    path(
        "access-codes/<int:code_id>/change/",
        change_access_code,
        name="change_access_code",
    ),

    path(
        "student/join-code/",
        redeem_student_code,
        name="redeem_student_code",
    ),

    path(
        "parent/section-code/",
        redeem_parent_code,
        name="redeem_parent_code",
    ),

    path(
        "management/history/",
        management_history,
        name="management_history",
    ),

    path(
        "management/<str:resource_type>/",
        management_records,
        name="management_records",
    ),

    path(
        "management/<str:resource_type>/<int:resource_id>/",
        manage_academic_record,
        name="manage_academic_record",
    ),

       path(
        "copy-subjects/",
        copy_subjects,
        name="copy_subjects",
    ),

]