from django.urls import path

from .views import (
    ai_transform,
    supported_languages,
    tts_test,
)

from .preference_views import (
    student_preferences,
    reset_student_preferences,
)

from .parent_preference_views import (
    parent_preferences,
    reset_parent_preferences,
)

app_name = "accessibility"

urlpatterns = [
    path("teacher/preferences/", student_preferences, {"role": "TEACHER"}),
    path("teacher/preferences/reset/", reset_student_preferences, {"role": "TEACHER"}),

    path(
        "transform/",
        ai_transform,
        name="ai_transform",
    ),

    path(
        "languages/",
        supported_languages,
        name="supported_languages",
    ),

    path(
        "tts-test/",
        tts_test,
        name="tts_test",
    ),

    path(
        "student/preferences/",
        student_preferences,
    ),
    path(
        "student/preferences/reset/",
        reset_student_preferences,
    ),

    path(
        "parent/preferences/",
        parent_preferences,
    ),
    path(
        "parent/preferences/reset/",
        reset_parent_preferences,
    ),

]
urlpatterns += [path("school-admin/preferences/", student_preferences, {"role": "SCHOOL_ADMIN"})]
