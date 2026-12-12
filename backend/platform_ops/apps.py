from django.apps import AppConfig


class PlatformOpsConfig(AppConfig):
    name = 'platform_ops'

    def ready(self):
        from . import notice_signals  # noqa: F401
