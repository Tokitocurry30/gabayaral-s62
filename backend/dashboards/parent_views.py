from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from academics.enrollment_views import get_role_membership
from schools.models import SchoolRoleAssignment, GuardianConnectionRequest
from schools.guardian_views import active_guardian_links


@never_cache
@require_GET
def parent_dashboard(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.PARENT)
    if error is not None:
        return error
    links = active_guardian_links(membership.school_id).filter(guardian=membership).select_related(
        "section_enrollment__membership__user", "section_enrollment__section__grade_level"
    ).order_by("pk")
    children = [{"guardian_link_id": link.pk, "student_id": link.section_enrollment.membership.user_id,
                 "student_name": link.section_enrollment.membership.user.get_full_name(),
                 "relationship": link.relationship, "section": link.section_enrollment.section.name,
                 "grade_level": link.section_enrollment.section.grade_level.name} for link in links]
    requests = GuardianConnectionRequest.objects.filter(guardian=membership,
        section_enrollment__membership__school_id=membership.school_id,
        section_enrollment__section__grade_level__school_id=membership.school_id,
    ).order_by("-created_at", "-pk")
    return JsonResponse({"school_id": membership.school_id,
        "parent": {"id": membership.user_id, "name": membership.user.get_full_name()},
        "children": children, "total_connections": len(children),
        "connection_requests": [{"id": row.pk, "status": row.status, "relationship": row.relationship,
                                  "created_at": row.created_at.isoformat()} for row in requests]})
