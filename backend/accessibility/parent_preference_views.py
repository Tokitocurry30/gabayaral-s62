from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.cache import never_cache
from accounts.views import read_json
from academics.enrollment_views import get_role_membership
from .models import AccessibilityPreference
from .preference_views import DEFAULTS, validate_preferences, serialize_preferences, save_preferences


@never_cache
@csrf_protect
@require_http_methods(['GET', 'PATCH'])
def parent_preferences(request):
    membership, error = get_role_membership(request, 'PARENT')
    if error is not None:
        return error
    if request.method == 'GET':
        record = AccessibilityPreference.objects.filter(user_id=membership.user_id).first()
        return JsonResponse(serialize_preferences(record))
    try:
        values = validate_preferences(read_json(request))
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse(serialize_preferences(save_preferences(request.user, values)))


@never_cache
@csrf_protect
@require_POST
def reset_parent_preferences(request):
    membership, error = get_role_membership(request, 'PARENT')
    if error is not None:
        return error
    return JsonResponse(serialize_preferences(save_preferences(request.user, DEFAULTS)))
