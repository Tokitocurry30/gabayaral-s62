
import json

from accounts.services.account_audit import record_change
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from accounts.models import EmailVerificationToken

from accounts.services.email_verification import (
    hash_verification_token,
)

from django.core.validators import validate_email

from accounts.services.email_verification import (
    request_email_verification,
)

User = get_user_model()


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# VERIFY EMAIL AND ACTIVATE ACCOUNT
# ==========================================

@require_POST
@csrf_protect
def verify_email(request):

    try:
        data = json.loads(request.body)

        if not isinstance(data, dict):
            raise ValueError

    except (ValueError, UnicodeDecodeError):
        return error_response("Invalid JSON request.")

    token = data.get("token")
    password = data.get("password")
    confirm_password = data.get("confirm_password")

    if (
        not isinstance(token, str)
        or not token.strip()
        or len(token) > 200
    ):
        return error_response(
            "Invalid verification token."
        )

    if (
        not isinstance(password, str)
        or not password.strip()
        or not isinstance(confirm_password, str)
        or len(password) > 1024
    ):
        return error_response(
            "A valid password is required."
        )

    if password != confirm_password:
        return error_response(
            "Passwords do not match."
        )

    token_hash = hash_verification_token(
        token.strip()
    )

    invalid_message = (
        "Invalid or expired verification token."
    )

    with transaction.atomic():

        reference = (
            EmailVerificationToken.objects.filter(
                token_hash=token_hash,
            ).first()
        )

        if reference is None:
            return error_response(invalid_message)

        # Lock user first to maintain consistent
        # locking order with token generation.

        user = User.objects.select_for_update().get(
            pk=reference.user_id,
        )

        verification = (
            EmailVerificationToken.objects
            .select_for_update()
            .filter(
                pk=reference.pk,
                user=user,
                token_hash=token_hash,
            ).first()
        )

        now = timezone.now()

        if (
            verification is None
            or verification.used_at is not None
            or verification.revoked_at is not None
            or verification.expires_at <= now
        ):
            return error_response(invalid_message)

        # Token must belong to the current email.

        if verification.email != user.email:
            return error_response(invalid_message)

        # Never activate existing disabled accounts.

        if (
            not user.registration_pending
            or user.is_active
            or user.is_email_verified
            or user.has_usable_password()
            or user.is_staff
            or user.is_superuser
        ):
            return error_response(invalid_message)

        try:
            validate_password(
                password,
                user=user,
            )

        except ValidationError as error:

            return JsonResponse(
                {
                    "error": "Password validation failed.",
                    "details": error.messages,
                },
                status=400,
            )

        # Establish credentials using the password
        # supplied by the verified email owner.

        user.set_password(password)

        user.is_email_verified = True
        user.email_verified_at = now
        user.is_active = True
        user.registration_pending = False

        user.save(
            update_fields=[
                "password",
                "is_email_verified",
                "email_verified_at",
                "is_active",
                "registration_pending",
            ],
        )

        record_change(user,"Registration email verified")

        # Consume the verification token.

        verification.used_at = now

        verification.save(
            update_fields=["used_at"],
        )

        # Revoke all remaining unused tokens.

        EmailVerificationToken.objects.filter(
            user=user,
            used_at__isnull=True,
            revoked_at__isnull=True,
        ).update(
            revoked_at=now,
        )

    return JsonResponse(
        {
            "message": (
                "Email verified successfully. "
                "You may now log in."
            ),
            "is_email_verified": True,
            "is_active": True,
        },
        status=200,
    )

    
# ==========================================
# RESEND EMAIL VERIFICATION
# ==========================================

@require_POST
@csrf_protect
def resend_verification(request):

    try:
        data = json.loads(request.body)

        if not isinstance(data, dict):
            raise ValueError

    except (ValueError, UnicodeDecodeError):
        return error_response(
            "Invalid JSON request."
        )

    email = data.get("email")

    if not isinstance(email, str):
        return error_response(
            "A valid email address is required."
        )

    email = email.strip().lower()

    if not email or len(email) > 254:
        return error_response(
            "A valid email address is required."
        )

    try:
        validate_email(email)

    except ValidationError:
        return error_response(
            "Invalid email address."
        )

    # Generic response prevents disclosure
    # of whether an account exists.

    response = {
        "message": (
            "If your account is eligible for verification, "
            "a verification email will be sent."
        ),
    }

    user = User.objects.filter(
        email=email,
        registration_pending=True,
        is_active=False,
        is_email_verified=False,
        is_staff=False,
        is_superuser=False,
    ).first()

    if user is not None:

        if not user.has_usable_password():

            request_email_verification(user)

    return JsonResponse(
        response,
        status=202,
    )

