from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.crypto import salted_hmac

from .managers import UserManager


# ==========================================
# GLOBAL USER ACCOUNT
# ==========================================

class User(AbstractUser):

    username = None

    email = models.EmailField(
        unique=True,
    )

    is_email_verified = models.BooleanField(
        default=False,
    )

    email_verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    registration_pending = models.BooleanField(
    default=False,
)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def _get_session_auth_hash(self, secret=None):
        if self.is_email_verified:
            return super()._get_session_auth_hash(secret)
        # Pre-rollout unverified sessions used the ordinary Django hash.
        return salted_hmac("accounts.unverified-session", self.password,
                           secret=secret, algorithm="sha256").hexdigest()

    def __str__(self):
        return self.email


# ==========================================
# PLATFORM ROLE ASSIGNMENT
# ==========================================

class PlatformRoleAssignment(models.Model):

    class Role(models.TextChoices):

        PLATFORM_ADMIN = "PLATFORM_ADMIN", "Platform Admin"
        PLATFORM_DEVELOPER = "PLATFORM_DEVELOPER", "Platform Developer"

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="platform_role_assignments",
    )

    role = models.CharField(
        max_length=30,
        choices=Role.choices,
    )

    is_active = models.BooleanField(default=False)

    is_senior = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=["user", "role"],
                name="unique_user_platform_role",
            ),
            models.CheckConstraint(
                condition=models.Q(is_senior=False) | models.Q(role="PLATFORM_ADMIN"),
                name="senior_requires_platform_admin",
            )
        ]

    def __str__(self):
        return f"{self.user.email} - {self.role}"

    
# ==========================================
# EMAIL VERIFICATION TOKEN
# ==========================================

class EmailVerificationToken(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="email_verification_tokens",
    )

    email = models.EmailField()

    token_hash = models.CharField(
        max_length=64,
        unique=True,
    )

    expires_at = models.DateTimeField()

    used_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["user", "expires_at"],
                name="email_verify_user_exp_idx",
            ),
        ]

    def __str__(self):
        return f"Email verification #{self.pk}"


class AuthAttemptWindow(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveIntegerField()
