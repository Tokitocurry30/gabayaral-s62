"""HTTPS transport for GabayAral's single-recipient plain-text transactional mail."""
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
import requests


class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            if not message.recipients():
                continue
            if (len(message.to) != 1 or message.cc or message.bcc or message.attachments
                    or getattr(message, "alternatives", None) or message.content_subtype != "plain"):
                raise ValueError("Unsupported transactional message format.")
            try:
                with requests.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": "Bearer " + settings.RESEND_API_KEY},
                    json={"from": message.from_email, "to": message.to, "subject": message.subject,
                          "text": message.body},
                    timeout=10, allow_redirects=False,
                ) as response:
                    if not 200 <= response.status_code < 300 or not response.json().get("id"):
                        raise ValueError("Provider did not acknowledge delivery.")
            except (requests.RequestException, ValueError):
                if not self.fail_silently:
                    raise OSError("Transactional email provider did not confirm acceptance.") from None
                continue
            sent += 1
        return sent
