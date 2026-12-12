"""Report unavailable delivery without printing messages or guessing an SMTP server."""
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend


class UnconfiguredEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if email_messages and not self.fail_silently:
            raise ImproperlyConfigured("The transactional email sender is not configured.")
        return 0
