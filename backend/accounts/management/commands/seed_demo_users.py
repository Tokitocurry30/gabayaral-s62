from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from accounts.models import User

from schools.models import (
    School,
    SchoolMembership,
    SchoolRoleAssignment,
)


class Command(BaseCommand):

    help = "Create demonstration school users."

    @transaction.atomic
    def handle(self, *args, **options):

        # Prevent accidental execution on another database
        if connection.settings_dict["NAME"] != "gabayaral_dev":
            raise CommandError(
                "This command is restricted to gabayaral_dev."
            )

        try:
            school = School.objects.get(
                code="DEMO001",
                is_active=True,
            )

        except School.DoesNotExist:
            raise CommandError(
                "Active demonstration school does not exist."
            )

        demo_users = [

            (
                "teacher1@example.com",
                "Maria",
                "Santos",
                "TEACHER",
            ),

            (
                "teacher2@example.com",
                "Jose",
                "Reyes",
                "TEACHER",
            ),

            (
                "student1@example.com",
                "Juan",
                "Dela Cruz",
                "STUDENT",
            ),

            (
                "student2@example.com",
                "Angela",
                "Garcia",
                "STUDENT",
            ),

            (
                "student3@example.com",
                "Mark",
                "Flores",
                "STUDENT",
            ),

            (
                "parent1@example.com",
                "Ana",
                "Dela Cruz",
                "PARENT",
            ),

            (
                "parent2@example.com",
                "Robert",
                "Garcia",
                "PARENT",
            ),

        ]

        for email, first_name, last_name, role in demo_users:

            if User.objects.filter(email=email).exists():
                self.stdout.write(
                    f"Skipped existing user: {email}"
                )
                continue

            user = User.objects.create_user(
                email=email,
                password=None,
                first_name=first_name,
                last_name=last_name,
            )

            membership = SchoolMembership.objects.create(
                user=user,
                school=school,
                status=SchoolMembership.Status.ACTIVE,
            )

            SchoolRoleAssignment.objects.create(
                membership=membership,
                role=role,
                is_active=True,
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Created: {email} - {role}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Demo user creation completed."
            )
        )