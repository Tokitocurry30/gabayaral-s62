from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        from django.contrib.auth.signals import user_logged_in, user_logged_out
        from .services.account_audit import signed_in, signed_out

        user_logged_in.connect(signed_in, dispatch_uid="accounts.audit.sign_in")
        user_logged_out.connect(signed_out, dispatch_uid="accounts.audit.sign_out")
