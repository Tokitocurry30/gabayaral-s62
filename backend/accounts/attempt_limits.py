"""Shared attempt budgets for authentication endpoints. Keys contain no raw identities."""
import hashlib
import hmac
import json
import math
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from .models import AuthAttemptWindow


# Requests per 15 minutes, by client address and (where supplied) account.
BUDGETS = {
    "login": (120, 12),
    "register": (30, 5),
    "verify_email": (60, 12),
    "resend_verification": (30, 5),
    "forgot_password": (30, 5),
    "reset_password": (60, 12),
}
WINDOW = timedelta(minutes=15)


def consume(action, scope, identity, limit, now):
    digest = hmac.new(settings.SECRET_KEY.encode(),
                      f"{action}:{scope}:{identity}".encode(), hashlib.sha256).hexdigest()
    with transaction.atomic():
        bucket, created = AuthAttemptWindow.objects.select_for_update().get_or_create(
            key=digest, defaults={"expires_at": now + WINDOW, "attempts": 1})
        if created:
            # Expire old buckets in bounded batches. Skip buckets another worker is using.
            stale = list(AuthAttemptWindow.objects.select_for_update(skip_locked=True)
                         .filter(expires_at__lt=now - WINDOW).order_by("expires_at")
                         .values_list("pk", flat=True)[:16])
            if stale:
                AuthAttemptWindow.objects.filter(pk__in=stale).delete()
            return 0
        if bucket.expires_at <= now:
            bucket.expires_at = now + WINDOW
            bucket.attempts = 0
        if bucket.attempts >= limit:
            return max(1, math.ceil((bucket.expires_at - now).total_seconds()))
        bucket.attempts += 1
        bucket.save(update_fields=("expires_at", "attempts"))
        return 0


class AuthAttemptMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if request.method != "POST" or match.namespace not in ("accounts", "admin"):
            return None
        action = match.url_name
        if action not in BUDGETS or (match.namespace == "admin" and action != "login"):
            return None
        source_limit, account_limit = BUDGETS[action]
        now = timezone.now()
        wait = consume(action, "source", request.META.get("REMOTE_ADDR") or "unknown", source_limit, now)
        if not wait:
            if match.namespace == "admin":
                identity = request.POST.get("username")
            else:
                try:
                    data = json.loads(request.body)
                except (UnicodeError, ValueError, RecursionError):
                    data = None
                identity = data.get("email") if isinstance(data, dict) else None
            if isinstance(identity, str) and 0 < len(identity) <= 320 and identity.strip():
                wait = consume(action, "account", identity.strip().casefold(), account_limit, now)
        if wait:
            return JsonResponse({"error": "Too many attempts. Please try again later."}, status=429,
                                headers={"Retry-After": str(wait), "Cache-Control": "no-store"})
        return None
