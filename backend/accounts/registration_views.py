
import json

from accounts.services.account_audit import record_change
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from accounts.services.email_verification import (
    request_email_verification,
)

User = get_user_model()


@require_POST
@csrf_protect
def register_user(request):

    try:
        data = json.loads(request.body)

        if not isinstance(data, dict):
            raise ValueError

    except (ValueError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    first_name = data.get("first_name")
    last_name = data.get("last_name")
    email = data.get("email")

    fields = [
        first_name,
        last_name,
        email,
    ]

    if any(
        not isinstance(value, str) or not value.strip()
        for value in fields
    ):
        return JsonResponse(
            {"error": "All registration fields are required."},
            status=400,
        )

    first_name = first_name.strip()
    last_name = last_name.strip()
    email = email.strip().lower()

    forbidden_fields = {
        "role",
        "roles",
        "school_role",
        "platform_role",
        "is_staff",
        "is_superuser",
        "is_active",
        "groups",
        "user_permissions",
        "is_email_verified",
    }

    if forbidden_fields.intersection(data):
        return JsonResponse(
            {
                "error": (
                    "Account permissions cannot be "
                    "assigned through registration."
                )
            },
            status=400,
        )

    if set(data) != {"first_name", "last_name", "email"}:
        return JsonResponse({"error": "Unexpected registration fields."}, status=400)

    if (
        len(first_name) > 150
        or len(last_name) > 150
        or len(email) > 254
    ):
        return JsonResponse(
            {"error": "Registration field is too long."},
            status=400,
        )

    try:
        validate_email(email)

    except ValidationError:
        return JsonResponse(
            {"error": "Invalid email address."},
            status=400,
        )

    user = User(
        email=email,
        first_name=first_name,
        last_name=last_name,
        is_staff=False,
        is_superuser=False,
        is_active=False,
        registration_pending=True,
    )

    user.set_unusable_password()

    try:
        with transaction.atomic():

            if not User.objects.filter(
                email__iexact=email
            ).exists():
                user.save(force_insert=True)
                record_change(user,"Registration requested")

                request_email_verification(user)

    except IntegrityError:
        if not User.objects.filter(
            email__iexact=email
        ).exists():
            raise

    return JsonResponse(
        {
            "message": (
                "Registration request received. "
                "Account activation is required before login."
            ),
        },
        status=202,
    )
