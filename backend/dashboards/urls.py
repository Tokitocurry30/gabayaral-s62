from django.urls import path

from .views import (
    teacher_dashboard,
    student_dashboard,
)
from .parent_views import parent_dashboard

app_name = "dashboards"

urlpatterns = [

    path(
        "teacher/",
        teacher_dashboard,
        name="teacher_dashboard",
    ),

    path(
        "student/",
        student_dashboard,
        name="student_dashboard",
    ),

    path(
        "parent/",
        parent_dashboard,
    ),
    
]