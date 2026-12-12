from django.db import models
from django.conf import settings


class AccessibilityPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='accessibility_preference')
    text_size = models.PositiveSmallIntegerField(default=100)
    preferred_language = models.CharField(max_length=10, default='en')
    read_aloud_enabled = models.BooleanField(default=True)
    speech_rate = models.DecimalField(max_digits=3, decimal_places=2, default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(text_size__gte=100, text_size__lte=200), name='easyaccess_text_size_range'),
            models.CheckConstraint(condition=models.Q(speech_rate__gte=0.5, speech_rate__lte=2), name='easyaccess_speech_rate_range'),
        ]
