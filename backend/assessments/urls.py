
from django.urls import path
from .grade_review_views import teacher_grade_directory

from .activity_views import (
    teacher_activity_list,
    publish_teacher_activity,
    student_activity_list,
    submit_activity,
    teacher_activity_submissions,
    grade_submission,
)

from .quiz_views import (
    teacher_quiz_list,
    teacher_quiz_detail,
    publish_quiz,
    student_quiz_list,
)

from .quiz_attempt_views import (
    start_quiz,
    student_attempt_detail,
    submit_quiz,
    student_quiz_history,
    teacher_quiz_results,
    teacher_attempt_detail,
    grade_quiz_answer,
    release_quiz_grade,
)

from .my_tasks_views import (
    student_my_tasks,
    student_activity_detail,
    update_student_checklist,
)

from .revision_views import (
    request_revision,
    respond_revision,
    student_submission_history,
    teacher_submission_history,
)


from .download_views import download_submission_attachment
from .quiz_attempt_views import save_quiz_answers
from .quiz_attempt_views import recover_quiz_attempts
from .grade_views import release_activity_grade
from .student_grade_views import student_my_grades

from .grade_review_views import (
    student_grade_reviews,
    teacher_grade_reviews,
    resolve_grade_review,
)

from .grade_correction_views import (
    correct_grade,
    teacher_grade_history,
)



app_name = "assessments"


urlpatterns = [
    path("teacher/grade-records/", teacher_grade_directory),

    # ==========================================
    # TEACHER ACTIVITIES
    # ==========================================

    path(
        "teacher/activities/",
        teacher_activity_list,
        name="teacher_activity_list",
    ),

    path(
        "teacher/activities/<int:activity_id>/publish/",
        publish_teacher_activity,
        name="publish_teacher_activity",
    ),

    path(
        "teacher/activities/<int:activity_id>/submissions/",
        teacher_activity_submissions,
        name="teacher_activity_submissions",
    ),

    path(
        "teacher/submissions/<int:submission_id>/grade/",
        grade_submission,
        name="grade_submission",
    ),

    # ==========================================
    # STUDENT ACTIVITIES
    # ==========================================

    path(
        "student/activities/",
        student_activity_list,
        name="student_activity_list",
    ),

    path(
        "student/activities/<int:activity_id>/",
        student_activity_detail,
        name="student_activity_detail",
    ),

    path(
        "student/activities/<int:activity_id>/submit/",
        submit_activity,
        name="submit_activity",
    ),

    # ==========================================
    # STUDENT MYTASKS
    # ==========================================

    path(
        "student/my-tasks/",
        student_my_tasks,
        name="student_my_tasks",
    ),

    path(
        "student/my-tasks/<int:activity_id>/checklist/",
        update_student_checklist,
        name="update_student_checklist",
    ),

    # ==========================================
    # QUIZ MANAGEMENT
    # ==========================================

    path(
        "teacher/quizzes/",
        teacher_quiz_list,
        name="teacher_quiz_list",
    ),

    path(
        "teacher/quizzes/<int:quiz_id>/",
        teacher_quiz_detail,
        name="teacher_quiz_detail",
    ),

    path(
        "teacher/quizzes/<int:quiz_id>/publish/",
        publish_quiz,
        name="publish_quiz",
    ),

    path(
        "student/quizzes/",
        student_quiz_list,
        name="student_quiz_list",
    ),

    # ==========================================
    # STUDENT QUIZ ATTEMPTS
    # ==========================================

    path(
        "student/quizzes/<int:version_id>/start/",
        start_quiz,
        name="start_quiz",
    ),

    path(
        "student/quiz-attempts/",
        student_quiz_history,
        name="student_quiz_history",
    ),

    path(
        "student/quiz-attempts/<int:attempt_id>/",
        student_attempt_detail,
        name="student_attempt_detail",
    ),

    path(
        "student/quiz-attempts/<int:attempt_id>/submit/",
        submit_quiz,
        name="submit_quiz",
    ),

    # ==========================================
    # TEACHER QUIZ RESULTS
    # ==========================================

    path(
        "teacher/quizzes/<int:quiz_id>/results/",
        teacher_quiz_results,
        name="teacher_quiz_results",
    ),

    path(
        "teacher/quiz-attempts/<int:attempt_id>/",
        teacher_attempt_detail,
        name="teacher_attempt_detail",
    ),

    path(
        "teacher/quiz-answers/<int:answer_id>/grade/",
        grade_quiz_answer,
        name="grade_quiz_answer",
    ),

    path(
        "teacher/quiz-attempts/<int:attempt_id>/release/",
        release_quiz_grade,
        name="release_quiz_grade",
    ),

    path(
        "attachments/<int:attachment_id>/download/",
        download_submission_attachment,
        name="download_submission_attachment",
    ),

    path(
        "teacher/submissions/<int:submission_id>/revisions/",
        request_revision,
        name="request_revision",
    ),

    path(
        "teacher/submissions/<int:submission_id>/history/",
        teacher_submission_history,
        name="teacher_submission_history",
    ),

    path(
        "student/submissions/<int:submission_id>/history/",
        student_submission_history,
        name="student_submission_history",
    ),

    path(
        "student/submissions/<int:submission_id>/revisions/<int:revision_id>/respond/",
        respond_revision,
        name="respond_revision",
    ),


    path(
        "student/quiz-attempts/<int:attempt_id>/save/",
        save_quiz_answers,
        name="save_quiz_answers",
    ),

    path(
        "student/quiz-attempts/recover/",
        recover_quiz_attempts,
        name="recover_quiz_attempts",
    ),

    path(
        "teacher/submissions/<int:submission_id>/release/",
        release_activity_grade,
    ),

    path(
        "student/my-grades/",
        student_my_grades,
    ),

     path(
        "student/grade-reviews/",
        student_grade_reviews,
    ),
    path(
        "teacher/grade-reviews/",
        teacher_grade_reviews,
    ),
    path(
        "teacher/grade-reviews/<int:review_id>/resolve/",
        resolve_grade_review,
    ),

      path(
        "teacher/grade-records/<int:grade_id>/correct/",
        correct_grade,
    ),
    path(
        "teacher/grade-records/<int:grade_id>/history/",
        teacher_grade_history,
    ),

]
from .student_grade_views import student_grade_changes

urlpatterns += [path("student/my-grades/<int:grade_id>/changes/", student_grade_changes)]
