
import logging
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from django.db import transaction

from accounts.models import EmailVerificationToken
from accounts.services.email_verification import (
    create_verification_token,
    request_email_verification,
    hash_verification_token,
)

User = get_user_model()


@override_settings(
    MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
    DEFAULT_FROM_EMAIL="noreply@gabayaral.test",
    EMAIL_VERIFICATION_TIMEOUT=3600,
)
class EmailVerificationServiceTests(TransactionTestCase):

    reset_sequences = True

    def create_pending_user(self):
        user = User(
            email="pending-service@test.com",
            first_name="Pending",
            last_name="Service",
            is_active=False,
            is_email_verified=False,
            registration_pending=True,
        )
        user.set_unusable_password()
        user.save()
        return user

    def test_token_is_hashed_in_database(self):
        user = self.create_pending_user()

        raw_token = create_verification_token(user)

        self.assertIsNotNone(raw_token)
        self.assertNotEqual(
            raw_token,
            EmailVerificationToken.objects.get(user=user).token_hash,
        )
        self.assertEqual(
            hash_verification_token(raw_token),
            EmailVerificationToken.objects.get(user=user).token_hash,
        )

    def test_resend_cooldown_blocks_second_token(self):
        user = self.create_pending_user()

        first_token = create_verification_token(user)
        second_token = create_verification_token(user)

        self.assertIsNotNone(first_token)
        self.assertIsNone(second_token)
        self.assertEqual(
            EmailVerificationToken.objects.filter(user=user).count(),
            1,
        )

    def test_previous_unused_token_is_revoked(self):
        user = self.create_pending_user()

        first_token = create_verification_token(user)
        self.assertIsNotNone(first_token)

        record = EmailVerificationToken.objects.get(user=user)
        record.created_at = timezone.now() - timedelta(seconds=61)
        record.save(update_fields=["created_at"])

        second_token = create_verification_token(user)

        self.assertIsNotNone(second_token)

        record.refresh_from_db()
        self.assertIsNotNone(record.revoked_at)

        self.assertEqual(
            EmailVerificationToken.objects.filter(
                user=user,
                used_at__isnull=True,
                revoked_at__isnull=True,
            ).count(),
            1,
        )

    
    def test_email_is_sent_after_commit(self):
        user = self.create_pending_user()

        # The email must wait until the outer transaction commits.
        with transaction.atomic():
            result = request_email_verification(user)
            self.assertEqual(len(mail.outbox), 0)

        self.assertTrue(result)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [user.email])


    def test_email_is_not_sent_when_transaction_rolls_back(self):
        user = self.create_pending_user()

        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                request_email_verification(user)
                raise RuntimeError("Simulated rollback")

        self.assertEqual(len(mail.outbox), 0)

        self.assertFalse(
            EmailVerificationToken.objects.filter(user=user).exists()
        )

    
    def test_delivery_failure_does_not_expose_token_in_logs(self):
        user = self.create_pending_user()
        captured_tokens = []

        def fail_email(user, raw_token):
            captured_tokens.append(raw_token)
            raise RuntimeError("Simulated mail failure")

        with self.assertLogs(
            "accounts.services.email_verification",
            level="ERROR",
        ) as captured:
            with patch(
                "accounts.services.email_verification.send_verification_email",
                side_effect=fail_email,
            ):
                # The callback executes only after this transaction commits.
                with transaction.atomic():
                    result = request_email_verification(user)
                    self.assertEqual(len(mail.outbox), 0)

        self.assertTrue(result)
        self.assertEqual(len(captured_tokens), 1)

        output = "\n".join(captured.output)

        self.assertIn(str(user.pk), output)
        self.assertNotIn("Simulated mail failure", output)
        self.assertNotIn(captured_tokens[0], output)

        record = EmailVerificationToken.objects.get(user=user)
        self.assertNotIn(record.token_hash, output)


    def test_configured_token_timeout_is_respected(self):
        user = self.create_pending_user()

        with override_settings(EMAIL_VERIFICATION_TIMEOUT=1800):
            raw_token = create_verification_token(user)

        self.assertIsNotNone(raw_token)

        record = EmailVerificationToken.objects.get(user=user)

        expected_expiry = record.created_at + timedelta(seconds=1800)

        self.assertAlmostEqual(
            record.expires_at.timestamp(),
            expected_expiry.timestamp(),
            delta=2,
        )
