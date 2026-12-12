from django.contrib import admin
from django.urls import include, path
from .views import health_check, readiness
from schools.registration_views import (
    submit_school_registration,
    my_school_registrations,
    admin_school_registrations,
    review_school_registration,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    # Authentication API
    path("api/auth/", include("accounts.urls")),

    # Backend Health Check
    path("api/health/ready/", readiness, name="readiness"),
    path("api/health/", health_check, name="health_check"),

    path("api/academics/", include("academics.urls")),

    path("api/communications/", include("communications.urls")),

    path("api/assessments/", include("assessments.urls")),

    path("api/guardians/", include("schools.guardian_urls")),

    path(
    "api/accessibility/",
    include("accessibility.urls"),
),

    path(
    "api/dashboard/",
    include("dashboards.urls"),
),

   path("api/platform/", include("platform_ops.urls")),

   path(
    "api/schools/registration/",
    submit_school_registration,
    name="submit_school_registration",
),

path(
    "api/schools/registration/me/",
    my_school_registrations,
    name="my_school_registrations",
),

path(
    "api/platform/admin/school-registrations/",
    admin_school_registrations,
    name="admin_school_registrations",
),

path(
    "api/platform/admin/school-registrations/<int:registration_id>/review/",
    review_school_registration,
    name="review_school_registration",
),

]

# S6.1: exact public development routes, after API and admin routes.
from .frontend_views import urlpatterns as frontend_urlpatterns
urlpatterns += frontend_urlpatterns
