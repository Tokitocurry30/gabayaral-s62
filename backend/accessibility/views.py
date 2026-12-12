from django.conf import settings
from django.utils import timezone
from django.views.decorators.cache import never_cache
from .models import AccessibilityPreference
from django.shortcuts import render
from django.http import JsonResponse, Http404

from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import SchoolRoleAssignment
from schools.guardian_views import active_guardian_links

from academics.views import valid_id
from academics.enrollment_views import get_role_membership

from communications.announcement_service import (
    latest_versions,
    teacher_offerings,
    student_announcements,
)

from communications.parent_views import (
    child_announcements,
    child_enrollments,
)

from assessments.models import Activity, ActivityVersion

from assessments.activity_service import (
    teacher_activities,
    student_activities,
)

from .ai_service import (
    transform_content,
    AIServiceError,
    LANGUAGES,
)


# ==========================================
# ACCESSIBLE CONTENT AUTHORIZATION
# ==========================================

def get_accessible_content(
    membership,
    role,
    content_type,
    content_id,
    guardian_link_id=None,
    activity_version_id=None,
):

    # ==========================================
    # TEACHER CONTENT
    # ==========================================

    if role == SchoolRoleAssignment.Role.TEACHER:

        if content_type == "announcement":

            record = latest_versions().filter(
                pk=content_id,
                announcement__author=membership,
                targets__subject_offering_id__in=(
                    teacher_offerings(membership)
                ),
            ).distinct().first()

            return record.content if record else None

        if content_type == "activity":

            record = teacher_activities(
                membership
            ).filter(pk=content_id).first()

            return activity_instructions(record, activity_version_id)

    # ==========================================
    # STUDENT CONTENT
    # ==========================================

    if role == SchoolRoleAssignment.Role.STUDENT:

        if content_type == "announcement":

            versions, enrollments = student_announcements(
                membership
            )

            record = versions.filter(
                pk=content_id
            ).first()

            return record.content if record else None

        if content_type == "activity":

            activities, enrollments = student_activities(
                membership
            )

            record = activities.filter(
                pk=content_id
            ).first()

            return activity_instructions(record, activity_version_id)

    # ==========================================
    # PARENT CONTENT
    # ==========================================

    if role == SchoolRoleAssignment.Role.PARENT:

        if not valid_id(guardian_link_id):
            return None

        link = active_guardian_links(
            membership.school_id
        ).filter(
            pk=guardian_link_id,
            guardian=membership,
        ).first()

        if link is None:
            return None

        if content_type == "announcement":

            record = child_announcements(link).filter(
                pk=content_id
            ).first()

            return record.content if record else None

        if content_type == "activity":

            enrollments = child_enrollments(link)

            record = Activity.objects.filter(
                pk=content_id,
                author__school_id=membership.school_id,
                subject_offering_id__in=(
                    enrollments.values_list(
                        "subject_offering_id",
                        flat=True,
                    )
                ),
                is_active=True,
            ).first()

            return activity_instructions(record, activity_version_id)

    return None


def activity_instructions(record, version_id=None):
    if record is None:
        return None
    version = ActivityVersion.objects.filter(activity=record, published_at__lte=timezone.now()).order_by("-version_number", "-pk").first()
    if version is None or (version_id is not None and version.pk != version_id):
        return None
    return version.instructions


# ==========================================
# AI ACCESSIBILITY ENDPOINT
# ==========================================

@require_POST
@never_cache
@csrf_protect
def ai_transform(request):

    if not request.user.is_authenticated:

        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    data = read_json(request)

    if not isinstance(data, dict):

        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    role = data.get("role")
    content_type = data.get("content_type")
    content_id = data.get("content_id")
    operation = data.get("operation")
    language = data.get("language")
    activity_version_id = data.get("activity_version_id")
    guardian_link_id = data.get("guardian_link_id")

    allowed_roles = (
        SchoolRoleAssignment.Role.TEACHER,
        SchoolRoleAssignment.Role.STUDENT,
        SchoolRoleAssignment.Role.PARENT,
    )

    # Validate role

    if role not in allowed_roles:

        return JsonResponse(
            {"error": "Unsupported role."},
            status=400,
        )

    # Validate school membership and permissions

    membership, error = get_role_membership(
        request,
        role,
    )

    if error is not None:
        return error

    # Validate content type

    if content_type not in ("announcement", "activity"):

        return JsonResponse(
            {"error": "Invalid content type."},
            status=400,
        )

    # Validate content ID

    if not valid_id(content_id):

        return JsonResponse(
            {"error": "Invalid content ID."},
            status=400,
        )

    # Validate AI operation

    if operation not in (
        "summarize",
        "simplify",
        "translate",
    ):

        return JsonResponse(
            {"error": "Invalid AI operation."},
            status=400,
        )

    if activity_version_id is not None and (content_type != "activity" or not valid_id(activity_version_id)):
        return JsonResponse({"error": "Invalid activity version ID."}, status=400)

    if "language" not in data:
        language = AccessibilityPreference.objects.filter(user=request.user).values_list("preferred_language", flat=True).first() or "en"

    # Validate selected language

    if not isinstance(language, str) or language not in LANGUAGES:

        return JsonResponse(
            {"error": "Unsupported language."},
            status=400,
        )

    # Retrieve authorized school content

    original_text = get_accessible_content(
        membership=membership,
        role=role,
        content_type=content_type,
        content_id=content_id,
        guardian_link_id=guardian_link_id,
        activity_version_id=activity_version_id,
    )

    if original_text is None:

        return JsonResponse(
            {"error": "Content not found."},
            status=404,
        )

    # Prevent empty content from being sent to Gemini

    if not original_text.strip():

        return JsonResponse(
            {"error": "There is no content to process."},
            status=400,
        )

    # Limit AI input length

    if len(original_text) > 20000:

        return JsonResponse(
            {"error": "Content exceeds the AI processing limit."},
            status=400,
        )

    # Process content using Gemini

    try:

        result = transform_content(
            text=original_text,
            operation=operation,
            language=language,
        )

    except AIServiceError as exc:

        return JsonResponse(
            {"error": str(exc)},
            status=503,
        )

    # Return original and AI-generated content

    return JsonResponse({
        "message": "Content processed successfully.",
        "content_type": content_type,
        "content_id": content_id,
        "operation": operation,
        "language": language,
        "original_text": original_text,
        "generated_text": result,
        "is_ai_generated": True,
        "disclaimer": (
            "AI-generated content may contain errors. "
            "Refer to the original teacher instructions."
        ),
    })


# ==========================================
# SUPPORTED LANGUAGES ENDPOINT
# ==========================================

@require_GET
def supported_languages(request):

    if not request.user.is_authenticated:

        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    return JsonResponse({
        "total_languages": len(LANGUAGES),
        "languages": [
            {
                "code": code,
                "name": name,
            }
            for code, name in LANGUAGES.items()
        ],
    })


# ==========================================
# TEXT-TO-SPEECH TEST PAGE
# ==========================================

@require_GET
def tts_test(request):

    # Only allow the test page in development mode

    if not settings.DEBUG:
        raise Http404

    return render(
        request,
        "accessibility/tts_test.html",
        {
            "languages": LANGUAGES,
        }
    )