"""Shared account recovery and verified account management."""
import hashlib
import logging

from django.conf import settings
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from django.views.decorators.debug import sensitive_variables

from .services.account_audit import record_change
from .views import read_json

User = get_user_model()
logger = logging.getLogger("gabayaral.accounts")
EMAIL_CHANGE_SALT = "accounts.verify-new-email"


class EmailChangeProof(PasswordResetTokenGenerator):
    key_salt = "gabayaral.accounts.EmailChangeProof"


email_change_proof = EmailChangeProof()


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def valid_address(raw):
    if not isinstance(raw, str):
        return None
    address = raw.strip().lower()
    try:
        validate_email(address)
    except ValidationError:
        return None
    return address if len(address) <= 254 else None


def eligible(user):
    return user and user.is_active and user.is_email_verified and not user.registration_pending and user.has_usable_password()


def cooldown(action, identity):
    digest = hashlib.sha256(identity.encode()).hexdigest()
    return cache.add("account-mail-" + action + "-" + digest, True, timeout=60)


@sensitive_variables()
def deliver(subject, message, recipient):
    def send():
        try:
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [recipient])
        except Exception:
            logger.error("Account email delivery failed.")
    transaction.on_commit(send)


@require_POST
@csrf_protect
@never_cache
@sensitive_variables()
def forgot_password(request):
    data = read_json(request)
    address = valid_address(data.get("email")) if isinstance(data, dict) else None
    if not address:
        return error("Enter a valid email address.")
    return RecoveryReceipt(address)


class RecoveryReceipt(JsonResponse):
    """Resolve the mailbox only after the HTTP server sends the generic receipt."""
    def __init__(self, address):
        super().__init__({"message":"If the account is eligible, a reset code will be sent."}, status=202)
        self["Content-Length"] = str(len(self.content))
        self.address = address

    def close(self):
        try:
            if not self.closed:
                dispatch_recovery(self.address)
        except Exception:
            logger.error("Recovery dispatch failed.")
        finally:
            super().close()


@sensitive_variables()
def dispatch_recovery(address):
    if cooldown("reset", address):
        user = User.objects.filter(email__iexact=address).first()
        if eligible(user):
            token = default_token_generator.make_token(user)
            link = (f" Open {settings.GABAYARAL_PUBLIC_ORIGIN}/pages/auth/reset-password.html"
                    if settings.GABAYARAL_PUBLIC_ORIGIN else "")
            deliver("GabayAral password reset",
                    "Open Reset Password in GabayAral and enter this single-use code within one hour.\n\n"
                    + token + "\n\nIf you did not request a reset, you can ignore this email." + link, user.email)


@require_POST
@csrf_protect
@never_cache
@sensitive_variables()
@transaction.atomic
def reset_password(request):
    data = read_json(request)
    if not isinstance(data, dict):
        return error("Invalid request.")
    address = valid_address(data.get("email"))
    token = data.get("token")
    user = User.objects.select_for_update().filter(email__iexact=address).first() if address else None
    if not eligible(user) or not isinstance(token, str) or len(token)>256 or not default_token_generator.check_token(user, token):
        return error("The reset code is invalid or expired.")
    failure = set_password(user, data)
    if failure is not None:
        return failure
    record_change(user, "Password reset")
    return JsonResponse({"message":"Password reset. You can now sign in."})


@sensitive_variables()
def set_password(user, data):
    password = data.get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 1024 or password != data.get("confirm_password"):
        return error("Enter matching passwords.")
    try:
        validate_password(password, user)
    except ValidationError as exc:
        return JsonResponse({"error":"Choose a stronger password.", "details":exc.messages},status=400)
    user.set_password(password)
    user.save(update_fields=["password"])
    return None


@require_POST
@csrf_protect
@never_cache
@sensitive_variables()
@transaction.atomic
def manage_account(request, action):
    if not request.user.is_authenticated:
        return error("Sign in to manage your account.",401)
    user = User.objects.select_for_update().get(pk=request.user.pk)
    if not eligible(user) or user.get_session_auth_hash() != request.session.get("_auth_user_hash"):
        return error("Sign in again.",403)
    data = read_json(request)
    if not isinstance(data, dict):
        return error("Invalid request.")
    if action == "profile":
        if set(data) != {"first_name","last_name"}:
            return error("Only first and last names can be updated.")
        for key,value in data.items():
            if not isinstance(value,str) or not value.strip() or len(value)>150:
                return error("Enter valid first and last names.")
            setattr(user,key,value.strip())
        user.save(update_fields=["first_name","last_name"])
        record_change(user, "Profile name changed")
        return JsonResponse({"message":"Profile updated."})
    current = data.get("current_password")
    if not isinstance(current,str) or len(current)>1024 or not user.check_password(current):
        return error("Current password is incorrect.")
    if action == "password":
        if current == data.get("password"):
            return error("Choose a different password.")
        failure = set_password(user,data)
        if failure is not None:
            return failure
        update_session_auth_hash(request,user)
        record_change(user, "Password changed")
        return JsonResponse({"message":"Password changed."})
    if action == "request-email":
        address = valid_address(data.get("email"))
        if not address or address == user.email.lower():
            return error("Enter a different valid email address.")
        if cooldown("change",str(user.pk)) and not User.objects.filter(email__iexact=address).exists():
            payload = [user.pk,address,email_change_proof.make_token(user)]
            code = signing.dumps(payload,salt=EMAIL_CHANGE_SALT)
            deliver("Verify your new GabayAral email address",
                    "Confirm this code in your signed-in account within one hour.\n\n"+code, address)
        return JsonResponse({"message":"If the address is available, a confirmation code will be sent."},status=202)
    try:
        raw = data.get("token")
        if not isinstance(raw,str) or len(raw)>2048:
            raise ValueError
        uid,address,proof = signing.loads(raw,salt=EMAIL_CHANGE_SALT,max_age=3600)
        if uid!=user.pk or not email_change_proof.check_token(user,proof):
            raise ValueError
    except (ValueError, TypeError, signing.BadSignature):
        return error("The email change code is invalid or expired.")
    if User.objects.filter(email__iexact=address).exclude(pk=user.pk).exists():
        return error("This address is unavailable.",409)
    try:
        with transaction.atomic():
            user.email=address
            user.email_verified_at=timezone.now()
            user.set_password(current)
            user.save(update_fields=["email","email_verified_at","password"])
    except IntegrityError:
        return error("This address is unavailable.",409)
    update_session_auth_hash(request,user)
    record_change(user, "Verified sign-in email changed")
    return JsonResponse({"message":"Verified email address updated."})
