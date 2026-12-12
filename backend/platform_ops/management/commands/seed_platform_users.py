from django.conf import settings

from django.contrib.auth import get_user_model

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import transaction, connection

from accounts.models import PlatformRoleAssignment


class Command(BaseCommand):

    help = "Create local demonstration platform accounts."

    @transaction.atomic
    def handle(self, *args, **options):

        if not settings.DEBUG:

            raise CommandError(
                "Demo accounts require DEBUG=True."
            )

        if connection.settings_dict["NAME"] != "gabayaral_dev":

            raise CommandError(
                "This command is restricted to gabayaral_dev."
            )

        User = get_user_model()

        demo_accounts = [

            {
                "email": "platformadmin@example.com",

                "first_name": "Platform",

                "last_name": "Administrator",

                "role": "PLATFORM_ADMIN",
            },

            {
                "email": "developer@example.com",

                "first_name": "Platform",

                "last_name": "Developer",

                "role": "PLATFORM_DEVELOPER",
            },
        ]

        for account in demo_accounts:

            user, created = User.objects.get_or_create(

                email=account["email"],

                defaults={

                    "first_name": account["first_name"],

                    "last_name": account["last_name"],

                    "is_active": True,

                    "is_staff": False,

                    "is_superuser": False,
                },
            )

            if not created:

                self.stdout.write(
                    self.style.WARNING(
                        f"Existing account skipped: {user.email}"
                    )
                )

                continue

            user.set_unusable_password()

            user.save(
                update_fields=["password"],
            )

            PlatformRoleAssignment.objects.create(

                user=user,

                role=account["role"],

                is_active=True,
            )

            self.stdout.write(

                self.style.SUCCESS(
                    f"Created {user.email} - {account['role']}"
                )
            )

        self.stdout.write(

            self.style.SUCCESS(
                "Platform demo account setup completed."
            )
        )