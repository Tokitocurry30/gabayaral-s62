from pathlib import Path
import os
from django.conf import settings
from django.views.decorators.gzip import gzip_page
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe
from django.urls import path

# Use an explicit local frontend path when the source lives outside the legacy folder.
FRONTEND_ROOT = Path(os.environ.get("GABAYARAL_FRONTEND_ROOT", str(Path(__file__).resolve().parents[2] / "frontend"))).expanduser().absolute()
PUBLIC_FILES = ('favicon.ico', 'index.html', 'pages/auth/login.html', 'pages/auth/signup.html', 'pages/auth/forgot-password.html', 'pages/auth/reset-password.html', 'pages/auth/verify-email.html', 'pages/auth/email-verification.html', 'assets/css/style.css', 'assets/css/components.css', 'assets/css/responsive.css', 'assets/css/auth.css', 'assets/css/landing.css', 'assets/js/auth.js', 'assets/js/landing.js')

def frontend_enabled():
    return settings.GABAYARAL_ENVIRONMENT in {"DEVELOPMENT", "TESTING"} or settings.GABAYARAL_HOSTED_FRONTEND


@require_safe
def public_frontend(request, filename="index.html"):
    if not frontend_enabled() or filename not in PUBLIC_FILES:
        raise Http404
    root = FRONTEND_ROOT.absolute()
    target = root / filename
    try:
        if root.resolve(strict=True) != root or target.resolve(strict=True) != target or not target.is_file():
            raise Http404
        stream = target.open("rb")
    except (OSError, RuntimeError):
        raise Http404
    content_type = {".ico": "image/x-icon", ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}[target.suffix]
    if target.suffix in {".css", ".js"}:
        return public_asset(request, stream, content_type)
    response = FileResponse(stream, content_type=content_type)
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"
    if filename.endswith(".html"):
        scripts = "'self'"
        if filename == "index.html":
            scripts += " https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js"
        response["Content-Security-Policy"] = (
            f"default-src 'self'; script-src {scripts}; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
            "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
    return response

@gzip_page
def public_asset(request, stream, content_type):
    # Only allowlisted public CSS and JS can use the browser cache.
    response = FileResponse(stream, content_type=content_type)
    response["Cache-Control"] = "public, max-age=120"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"
    return response


urlpatterns = [path("", public_frontend, name="frontend_home")] + [
    path(name, public_frontend, {"filename": name}) for name in PUBLIC_FILES
]


# S6.1 guarded workspace entry; role is a route parameter, not session authority.
from django.http import HttpResponse, JsonResponse
from django.utils.html import format_html
from accounts.views import active_memberships
from platform_ops.permissions import get_platform_role

SCHOOL_ROLES = {"SCHOOL_ADMIN", "TEACHER", "STUDENT", "PARENT"}
PLATFORM_ROLES = {"PLATFORM_ADMIN", "PLATFORM_DEVELOPER"}

@require_safe
def workspace_entry(request, role):
    if settings.GABAYARAL_ENVIRONMENT not in {"DEVELOPMENT", "TESTING"}:
        raise Http404
    return checked_workspace(request, role)


def checked_workspace(request, role):
    if not frontend_enabled() or role not in SCHOOL_ROLES | PLATFORM_ROLES:
        raise Http404
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)
    if not request.user.is_active:
        return JsonResponse({"error": "Account is inactive."}, status=403)
    if role in SCHOOL_ROLES:
        school_id = request.session.get("active_school_id")
        membership = active_memberships(request.user).filter(
            school_id=school_id, role_assignments__role=role,
            role_assignments__is_active=True,
        ).select_related("school").first() if school_id else None
        if membership is None:
            return JsonResponse({"error": "Workspace access denied."}, status=403)
        context = membership.school.name
    else:
        assignment, error = get_platform_role(request, role)
        if error is not None:
            return error
        context = "Platform workspace"
    # The school administrator's live page is enabled only for the integrated source version.
    # Missing role pages remain explicitly unavailable; authorization does not imply a working UI.
    available = (FRONTEND_ROOT / DASHBOARD_FILES[role]).is_file()
    entry_text = "Open authorized workspace" if available else "Frontend for this role is not included in this local copy."
    link = format_html('<p><a href="/{}">{}</a></p>', DASHBOARD_FILES[role], entry_text) if available else format_html('<p>{}</p>', entry_text)
    response = HttpResponse(format_html(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>GabayAral workspace</title>'
        '<link rel="stylesheet" href="/assets/css/style.css"><main><h1>Workspace authorized</h1>'
        '<p>{} — {}</p>{}<a href="/pages/auth/login.html">Return to workspace chooser / sign out</a></main></html>', role, context, link))
    response["Cache-Control"] = "no-store"
    return response

urlpatterns += [path("s61/workspace/<str:role>/", workspace_entry)]


# S6.1: guarded, read-only dashboard shells; prototype scripts are not executed.
import re
DASHBOARD_FILES = {'SCHOOL_ADMIN': 'pages/school-admin/dashboard.html', 'TEACHER': 'pages/teacher/dashboard.html', 'STUDENT': 'pages/student/dashboard.html', 'PARENT': 'pages/parent/dashboard.html', 'PLATFORM_ADMIN': 'pages/platform-admin/dashboard.html', 'PLATFORM_DEVELOPER': 'pages/platform-developer/dashboard.html'}
DASHBOARD_CSS = ('assets/css/layout.css', 'assets/css/parent.css', 'assets/css/platform-admin.css', 'assets/css/platform-developer.css', 'assets/css/school-admin.css', 'assets/css/student.css', 'assets/css/teacher.css')

@require_safe
def guarded_dashboard(request, role):
    # Reuse the same server-side authorization on every direct request.
    authorization = checked_workspace(request, role)
    if authorization.status_code != 200:
        return authorization
    filename = DASHBOARD_FILES[role]
    root = FRONTEND_ROOT.absolute()
    target = root / filename
    try:
        if root.resolve(strict=True) != root or target.resolve(strict=True) != target or not target.is_file():
            raise Http404
        html = target.read_text(encoding="utf-8-sig")
    except (OSError, RuntimeError, UnicodeError):
        raise Http404
    if role == "PLATFORM_DEVELOPER" and any(marker in html for marker in LIVE_MARKERS):
        return live_school_response(html, PLATFORM_DEVELOPER_SCRIPTS)
    if role == "PLATFORM_ADMIN" and any(marker in html for marker in LIVE_MARKERS):
        return live_school_response(html, PLATFORM_ADMIN_SCRIPTS)
    if role == "PARENT" and any(marker in html for marker in LIVE_MARKERS):
        return live_school_response(html, PARENT_SCRIPTS)
    if role == "STUDENT" and any(marker in html for marker in LIVE_MARKERS):
        return live_school_response(html, STUDENT_SCRIPTS)
    if role == "TEACHER" and any(marker in html for marker in LIVE_MARKERS):
        return live_teacher_response(html)
    if role == "SCHOOL_ADMIN" and any(marker in html for marker in LIVE_MARKERS):
        return live_school_response(html)
    if settings.GABAYARAL_ENVIRONMENT in {"STAGING", "PRODUCTION"}:
        raise Http404
    # Preserve the layout, but prevent prototype actions and fake client-side state.
    html = re.sub(r"<script\b[^>]*>.*?</script\s*>", "", html, flags=re.I | re.S)
    banner = '<div style="padding:12px;background:#fff3cd;color:#302400;position:relative;z-index:9999">Authorized dashboard preview — sample content, not live records. <a href="/pages/auth/login.html">Return to workspace chooser / sign out</a></div><div inert>'
    html, count = re.subn(r"(<body\b[^>]*>)", lambda m: m.group(1)+banner, html, count=1, flags=re.I)
    if count != 1 or not re.search(r"</body\s*>", html, re.I):
        raise Http404
    html = re.sub(r"</body\s*>", "</div></body>", html, count=1, flags=re.I)
    response = HttpResponse(html, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "script-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
    return response

PUBLIC_FILES += DASHBOARD_CSS
urlpatterns += [path(name, public_frontend, {"filename": name}) for name in DASHBOARD_CSS]
urlpatterns += [path(filename, guarded_dashboard, {"role": role}) for role, filename in DASHBOARD_FILES.items()]


# S6.2: only the version-marked, integrated School Admin pages may execute the
# reviewed live modules. Existing non-integrated dashboards remain inert.
LIVE_MARKER = 'name="gabayaral-live" content="s62-v1"'
# BeautifulSoup serializes attributes alphabetically, so check exact alternate order.
LIVE_MARKERS = (LIVE_MARKER, 'content="s62-v1" name="gabayaral-live"')
SCHOOL_WORKSPACE_PAGES = ('archives.html', 'copy-subjects.html', 'deactivation-request.html', 'easy-access.html', 'parent-codes.html', 'school-profile.html', 'school-setup.html', 'student-codes.html', 'student-enrollments.html', 'teacher-replacement.html')
LIVE_SCHOOL_PAGES = SCHOOL_WORKSPACE_PAGES + (
    "announcements.html",
    "grade-levels.html", "sections.html", "subject-library.html", "subject-offerings.html",
    "teachers.html", "teacher-invitations.html", "activity-history.html", "guardian-requests.html",
)
LIVE_ASSETS = ("assets/js/live-api.js", "assets/js/school-admin-live.js", "assets/js/layout.js", "assets/css/live-integration.css")
TEACHER_LIVE_ASSETS = ('assets/js/teacher-calendar-live.js', 'assets/js/teacher-easyaccess-live.js', 'assets/js/teacher-grades-live.js', 'assets/js/teacher-history-live.js', 'assets/js/teacher-quizzes-live.js', "assets/js/teacher-page-live.js", "assets/js/teacher-communications-live.js", "assets/js/teacher-live.js", "assets/js/teacher-offerings-live.js", "assets/js/teacher-submissions-live.js", "assets/js/teacher-notifications-live.js", "assets/js/teacher-guardian-requests-live.js")

TEACHER_LIVE_SCRIPTS = (
    "assets/js/live-api.js",
    "assets/js/layout.js",
    "assets/js/teacher-live.js",
)

TEACHER_OFFERINGS_LIVE_SCRIPTS = (
    "assets/js/live-api.js",
    "assets/js/layout.js",
    "assets/js/teacher-offerings-live.js",
)


def live_school_response(html, assets=LIVE_ASSETS):
    # Never execute the original prototype or third-party JavaScript.
    html = re.sub(r"<script\b[^>]*>.*?</script\s*>", "", html, flags=re.I | re.S)
    scripts = ''.join(f'<script src="/{name}" defer></script>' for name in assets if name.endswith(".js"))
    html, count = re.subn(r"</body\s*>", lambda match: scripts + match.group(0), html, count=1, flags=re.I)
    if count != 1:
        raise Http404
    response = HttpResponse(html, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"
    response["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    return response



def live_teacher_response(html, scripts_to_load=None):
    # Remove all demonstration and third-party JavaScript.
    html = re.sub(
        r"<script\b[^>]*>.*?</script\s*>",
        "",
        html,
        flags=re.I | re.S,
    )

    scripts = "".join(
        f'<script src="/{name}" defer></script>'
        for name in (scripts_to_load or TEACHER_LIVE_SCRIPTS)
    )

    html, script_count = re.subn(
        r"</body\s*>",
        lambda match: scripts + match.group(0),
        html,
        count=1,
        flags=re.I,
    )

    if script_count != 1:
        raise Http404

    # Keep sample content hidden until the authenticated API succeeds.
    html, section_count = re.subn(
        r'(<section\b(?=[^>]*\bclass=["\'][^"\']*\bteacher-content\b[^"\']*["\'])[^>]*)(>)',
        r'\1 hidden inert aria-busy="true"\2',
        html,
        count=1,
        flags=re.I,
    )

    if section_count != 1:
        raise Http404

    status_markup = (
        '<div id="teacherLiveStatus" class="ga-live-toolbar" '
        'role="status" aria-live="polite">'
        'Loading authorized Teacher workspace...</div>'
    )

    html, status_count = re.subn(
        r'(<section\b(?=[^>]*\bclass=["\'][^"\']*\bteacher-content\b[^"\']*["\'])[^>]*>)',
        lambda match: status_markup + match.group(1),
        html,
        count=1,
        flags=re.I,
    )

    if status_count != 1:
        raise Http404

    response = HttpResponse(
        html,
        content_type="text/html; charset=utf-8",
    )

    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"

    response["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'none'; "
        "form-action 'none'; "
        "frame-ancestors 'none'"
    )

    return response

@require_safe
def guarded_school_page(request, filename):
    authorization = checked_workspace(request, "SCHOOL_ADMIN")
    if authorization.status_code != 200:
        return authorization
    if filename not in LIVE_SCHOOL_PAGES:
        raise Http404
    root = FRONTEND_ROOT.absolute()
    target = root / "pages" / "school-admin" / filename
    try:
        if root.resolve(strict=True) != root or target.resolve(strict=True) != target or not target.is_file():
            raise Http404
        html = target.read_text(encoding="utf-8-sig")
    except (OSError, RuntimeError, UnicodeError):
        raise Http404
    if not any(marker in html for marker in LIVE_MARKERS):
        raise Http404
    if filename in SCHOOL_WORKSPACE_PAGES:
        return live_school_response(html, ("assets/js/live-api.js","assets/js/layout.js","assets/js/school-workspace.js"))
    if filename == "announcements.html":
        return live_school_response(html, ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/school-bulletins.js"))
    return live_school_response(html)


PUBLIC_FILES += LIVE_ASSETS
urlpatterns += [path(name, public_frontend, {"filename": name}) for name in LIVE_ASSETS]
PUBLIC_FILES += TEACHER_LIVE_ASSETS
urlpatterns += [path(name, public_frontend, {"filename": name}) for name in TEACHER_LIVE_ASSETS]

TEACHER_STUDENTS_LIVE_ASSETS = (
    "assets/js/teacher-students-live.js",
)

if "assets/js/teacher-students-live.js" not in PUBLIC_FILES:
    PUBLIC_FILES += TEACHER_STUDENTS_LIVE_ASSETS
    urlpatterns += [
        path(name, public_frontend, {"filename": name})
        for name in TEACHER_STUDENTS_LIVE_ASSETS
    ]






TEACHER_ACTIVITIES_LIVE_ASSETS = (
    "assets/js/teacher-activities-live.js",
)

if "assets/js/teacher-activities-live.js" not in PUBLIC_FILES:
    PUBLIC_FILES += TEACHER_ACTIVITIES_LIVE_ASSETS
    urlpatterns += [
        path(name, public_frontend, {"filename": name})
        for name in TEACHER_ACTIVITIES_LIVE_ASSETS
    ]

TEACHER_STUDENTS_LIVE_SCRIPTS = (
    "assets/js/live-api.js",
    "assets/js/layout.js",
    "assets/js/teacher-students-live.js",
)

TEACHER_ACTIVITIES_LIVE_SCRIPTS = (
    "assets/js/live-api.js",
    "assets/js/layout.js",
    "assets/js/teacher-activities-live.js",
)
TEACHER_SUBMISSIONS_LIVE_SCRIPTS = ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/teacher-submissions-live.js")
TEACHER_PAGE_MODULES = {'quizzes.html': 'assets/js/teacher-quizzes-live.js', 'grades.html': 'assets/js/teacher-grades-live.js', 'grade-reviews.html': 'assets/js/teacher-grades-live.js', 'teacher-calendar.html': 'assets/js/teacher-calendar-live.js', 'easyaccess.html': 'assets/js/teacher-easyaccess-live.js', 'activity-history.html': 'assets/js/teacher-history-live.js'}
TEACHER_COMMUNICATION_PAGES = ("announcements.html", "parent-acknowledgments.html", "clearpost.html")
LIVE_TEACHER_PAGES = tuple(TEACHER_PAGE_MODULES) + TEACHER_COMMUNICATION_PAGES + ("my-offerings.html", "my-students.html", "activities.html", "submissions.html", "notifications.html", "guardian-requests.html")
@require_safe
def guarded_teacher_page(request, filename):

    authorization = checked_workspace(request, "TEACHER")

    if authorization.status_code != 200:
        return authorization

    if filename not in LIVE_TEACHER_PAGES:
        raise Http404

    root = FRONTEND_ROOT.absolute()
    target = root / "pages" / "teacher" / filename

    try:

        if (
            root.resolve(strict=True) != root
            or target.resolve(strict=True) != target
            or not target.is_file()
        ):
            raise Http404

        html = target.read_text(encoding="utf-8-sig")

    except (OSError, RuntimeError, UnicodeError):
        raise Http404

    if not any(marker in html for marker in LIVE_MARKERS):
        raise Http404

    if filename == "my-students.html":
        scripts_to_load = TEACHER_STUDENTS_LIVE_SCRIPTS
    elif filename in TEACHER_PAGE_MODULES:
        scripts_to_load = ('assets/js/live-api.js', 'assets/js/layout.js', 'assets/js/teacher-page-live.js', TEACHER_PAGE_MODULES[filename])
    elif filename in TEACHER_COMMUNICATION_PAGES:
        scripts_to_load = ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/teacher-page-live.js",
                           "assets/js/teacher-communications-live.js")
    elif filename == "guardian-requests.html":
        scripts_to_load = ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/teacher-guardian-requests-live.js")
    elif filename == "notifications.html":
        scripts_to_load = ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/teacher-notifications-live.js")
    elif filename == "submissions.html":
        scripts_to_load = TEACHER_SUBMISSIONS_LIVE_SCRIPTS
    elif filename == "activities.html":
        scripts_to_load = TEACHER_ACTIVITIES_LIVE_SCRIPTS
    else:
        scripts_to_load = TEACHER_OFFERINGS_LIVE_SCRIPTS

    return live_teacher_response(
        html,
        scripts_to_load=scripts_to_load,
    )


urlpatterns += [path("pages/school-admin/" + filename, guarded_school_page, {"filename": filename}) for filename in LIVE_SCHOOL_PAGES]
urlpatterns += [path("pages/teacher/" + filename, guarded_teacher_page, {"filename": filename}) for filename in LIVE_TEACHER_PAGES]

LEARNING_VIEWS = "assets/js/learning-views.js"
PUBLIC_FILES += (LEARNING_VIEWS,)
urlpatterns.append(path(LEARNING_VIEWS, public_frontend, {"filename": LEARNING_VIEWS}))

STUDENT_SCRIPTS = ("assets/js/live-api.js", "assets/js/layout.js", LEARNING_VIEWS, "assets/js/student-workspace.js")
STUDENT_PAGES = ("activities", "announcements", "calendar", "grade-reviews", "grades",
                 "my-offerings", "my-tasks", "notifications", "quizzes", "settings", "submissions")


@require_safe
def guarded_student_page(request, page):
    return guarded_role_page(request, page, "STUDENT", STUDENT_PAGES, STUDENT_SCRIPTS)


def guarded_role_page(request, page, role, pages, scripts):
    authorization = checked_workspace(request, role)
    if authorization.status_code != 200:
        return authorization
    target = FRONTEND_ROOT.absolute() / "pages" / role.lower().replace("_", "-") / (page + ".html")
    if page not in pages or not target.is_file() or target.resolve() != target:
        raise Http404
    html = target.read_text(encoding="utf-8-sig")
    if not any(marker in html for marker in LIVE_MARKERS):
        raise Http404
    return live_school_response(html, scripts)


PUBLIC_FILES += (STUDENT_SCRIPTS[-1],)
urlpatterns += [path(STUDENT_SCRIPTS[-1], public_frontend, {"filename": STUDENT_SCRIPTS[-1]})]
urlpatterns += [path(f"pages/student/{page}.html", guarded_student_page, {"page": page}) for page in STUDENT_PAGES]

PUBLIC_FILES += ("assets/js/school-bulletins.js",)
urlpatterns += [path("assets/js/school-bulletins.js", public_frontend, {"filename": "assets/js/school-bulletins.js"})]

PARENT_SCRIPTS = ("assets/js/live-api.js", "assets/js/layout.js", LEARNING_VIEWS, "assets/js/parent-workspace.js")
PARENT_PAGES = ("acknowledgments", "announcements", "calendar", "child-progress", "children",
                "connections", "notifications", "settings")


@require_safe
def guarded_parent_page(request, page):
    return guarded_role_page(request, page, "PARENT", PARENT_PAGES, PARENT_SCRIPTS)


PUBLIC_FILES += (PARENT_SCRIPTS[-1],)
urlpatterns += [path(PARENT_SCRIPTS[-1], public_frontend, {"filename": PARENT_SCRIPTS[-1]})]
urlpatterns += [path(f"pages/parent/{page}.html", guarded_parent_page, {"page": page}) for page in PARENT_PAGES]

PUBLIC_FILES += ("assets/js/school-workspace.js",)
urlpatterns += [path("assets/js/school-workspace.js", public_frontend, {"filename":"assets/js/school-workspace.js"})]

PLATFORM_ADMIN_SCRIPTS = ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/platform-admin-workspace.js")
PLATFORM_ADMIN_PAGES = ('school-workspaces', 'workspace-details', 'platform-accounts', 'role-authorization', 'deactivation-requests', 'deactivation-review', 'restoration-review', 'developer-access-requests', 'governance-oversight', 'audit-events', 'service-health', 'maintenance-announcements', 'backup-recovery', 'security-incidents', 'notifications-security', 'platform-settings')


@require_safe
def guarded_platform_admin_page(request, page):
    return guarded_role_page(request, page, "PLATFORM_ADMIN", PLATFORM_ADMIN_PAGES, PLATFORM_ADMIN_SCRIPTS)


PUBLIC_FILES += (PLATFORM_ADMIN_SCRIPTS[-1],)
urlpatterns += [path(PLATFORM_ADMIN_SCRIPTS[-1], public_frontend, {"filename": PLATFORM_ADMIN_SCRIPTS[-1]})]
urlpatterns += [path(f"pages/platform-admin/{page}.html", guarded_platform_admin_page, {"page": page})
                for page in PLATFORM_ADMIN_PAGES]


PLATFORM_DEVELOPER_PAGES = ('access-requests', 'backup-recovery', 'code-quality-assurance', 'database-integrations', 'deployment-management', 'notifications-security', 'release-management', 'rollback-management', 'security-vulnerabilities', 'technical-documentation', 'technical-issues')
PLATFORM_DEVELOPER_SCRIPTS = ("assets/js/live-api.js", "assets/js/layout.js", "assets/js/platform-developer-workspace.js")


@require_safe
def guarded_platform_developer_page(request, page):
    return guarded_role_page(request, page, "PLATFORM_DEVELOPER", PLATFORM_DEVELOPER_PAGES, PLATFORM_DEVELOPER_SCRIPTS)


PUBLIC_FILES += (PLATFORM_DEVELOPER_SCRIPTS[-1],)
urlpatterns += [path(PLATFORM_DEVELOPER_SCRIPTS[-1], public_frontend, {"filename": PLATFORM_DEVELOPER_SCRIPTS[-1]})]
urlpatterns += [path(f"pages/platform-developer/{page}.html", guarded_platform_developer_page, {"page": page})
                for page in PLATFORM_DEVELOPER_PAGES]
