"""Fail closed when a live school page uses a stale selected school.

This optional request header does not authorize anything; existing views still
validate authenticated active memberships and roles. Older API clients remain
compatible. No session or database changes are made here.
"""
from django.http import JsonResponse


class WorkspaceContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        expected = request.headers.get("X-GabayAral-School")
        if expected is not None and request.path.startswith("/api/"):
            if not request.user.is_authenticated:
                return JsonResponse({"error": "Authentication required."}, status=401, headers={"Cache-Control": "no-store"})
            school = request.session.get("active_school_id")
            if type(school) is not int or str(school) != expected:
                return JsonResponse({"error": "Workspace changed. Reload this page before continuing."}, status=409, headers={"Cache-Control": "no-store"})
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
        return response
