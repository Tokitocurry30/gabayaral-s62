from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from .permissions import require_platform_developer
from .access_service import has_scoped_access, ENVIRONMENTS
from .admin_revocation_service import lock_admin_lifecycle
from .models import GovernanceHistory, TechnicalIssueHistory


@never_cache
@require_GET
@transaction.atomic
def protected_audit_summary(request):
    _, error = require_platform_developer(request)
    if error is not None:
        return error
    lock_admin_lifecycle()
    environment = getattr(settings, 'GABAYARAL_ENVIRONMENT', None)
    if environment not in ENVIRONMENTS:
        return JsonResponse({'error': 'Server environment not configured.'}, status=503)
    if not has_scoped_access(request.user, resource='PLATFORM_AUDIT_SUMMARY', environment=environment, permission='READ'):
        return JsonResponse({'error': 'Active matching access grant required.'}, status=403)
    # Aggregate technical counts only; no personal data, raw logs or school records.
    return JsonResponse({'resource': 'PLATFORM_AUDIT_SUMMARY', 'environment': environment,
                         'governance_events': GovernanceHistory.objects.count(),
                         'technical_issue_events': TechnicalIssueHistory.objects.count()})
