
import hashlib
import secrets
import logging

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from accounts.models import EmailVerificationToken


User = get_user_model()
logger = logging.getLogger(__name__)


# ==========================================
# HASH VERIFICATION TOKEN
# ==========================================

def hash_verification_token(token):

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# ==========================================
# GENERATE VERIFICATION TOKEN
# ==========================================

@transaction.atomic
def create_verification_token(user):

    user = User.objects.select_for_update().get(
        pk=user.pk,
    )

    if user.is_email_verified or not user.registration_pending:
     return None

    # Only pending public registrations are eligible.
    # Existing active or administratively disabled
    # accounts must not be automatically activated.

    if user.is_active or user.has_usable_password():
        return None

    now = timezone.now()

    # Limit repeated verification requests.
    recent_token = EmailVerificationToken.objects.filter(
        user=user,
        created_at__gte=now - timedelta(seconds=60),
    ).exists()

    if recent_token:
        return None

    # Revoke previous unused tokens.
    EmailVerificationToken.objects.filter(
        user=user,
        used_at__isnull=True,
        revoked_at__isnull=True,
    ).update(
        revoked_at=now,
    )

    raw_token = secrets.token_urlsafe(32)

    timeout = getattr(
        settings,
        "EMAIL_VERIFICATION_TIMEOUT",
        3600,
    )

    EmailVerificationToken.objects.create(
        user=user,
        email=user.email,
        token_hash=hash_verification_token(raw_token),
        expires_at=now + timedelta(seconds=timeout),
    )

    return raw_token


# ==========================================
# SEND VERIFICATION EMAIL
# ==========================================

def send_verification_email(user, raw_token):

    subject = "GabayAral - Verify Your Email"

    message = (
        "Welcome to GabayAral!\n\n"
        "Use the verification token below to verify "
        "your email address and complete your account "
        "registration.\n\n"
        f"Verification token:\n{raw_token}\n\n"
        "This token expires in one hour and can "
        "only be used once.\n\n"
        "If you did not request this registration, "
        "you may ignore this message.\n\n"
        "GabayAral Team"
    )

    if settings.GABAYARAL_PUBLIC_ORIGIN:
        message += f"\n\nOpen {settings.GABAYARAL_PUBLIC_ORIGIN}/pages/auth/verify-email.html"

    return send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


# ==========================================
# REQUEST EMAIL VERIFICATION
# ==========================================

def request_email_verification(user):

    raw_token = create_verification_token(user)

    if raw_token is None:
        return False

    def deliver_email():

        try:
            send_verification_email(user, raw_token)

        except Exception:
            logger.error(
                "Verification email delivery failed "
                "for user ID %s",
                user.pk,
            )

    transaction.on_commit(deliver_email)

    return True
