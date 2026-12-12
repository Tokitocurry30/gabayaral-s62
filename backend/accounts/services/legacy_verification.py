"""Mailbox proof for password-authenticated accounts created before verification."""
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from .account_audit import record_change


class LegacyMailboxToken(PasswordResetTokenGenerator):
    key_salt = "accounts.legacy-mailbox-proof"


proof = LegacyMailboxToken()


@transaction.atomic
def confirm_or_challenge(user, password, code):
    from accounts.recovery_views import cooldown, deliver

    locked = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not locked.is_active or locked.registration_pending or not locked.check_password(password):
        return JsonResponse({"error":"Invalid email or password."},status=401)
    if not locked.is_email_verified:
        if code is None:
            if cooldown("legacy",str(locked.pk)):
                deliver("Verify your GabayAral sign-in address",
                        "Enter this single-use code on the sign-in page within one hour.\n\n"+proof.make_token(locked),
                        locked.email)
            return JsonResponse({"verification_required":True,"message":"Enter the code sent to your sign-in email."},status=202)
        if not isinstance(code,str) or len(code)>256 or not proof.check_token(locked,code):
            return JsonResponse({"error":"Invalid or expired sign-in code."},status=400)
        locked.is_email_verified = True
        locked.email_verified_at = timezone.now()
        # Re-salt the same credential so old session cookies cannot regain access.
        locked.set_password(password)
        locked.save(update_fields=["is_email_verified","email_verified_at","password"])
        record_change(locked,"Existing sign-in email verified")
    # Keep the user returned by authenticate() and its backend association.
    user.password = locked.password
    user.is_email_verified = True
    return None
