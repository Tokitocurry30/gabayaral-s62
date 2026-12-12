"""Provision a fictional presentation school for four previously verified demo accounts."""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from academics.models import (GradeLevelSpace, Section, Subject, SubjectOffering, TeacherAssignment,
                             StudentSectionEnrollment, StudentEnrollment)
from accounts.models import PlatformRoleAssignment
from schools.models import School, SchoolMembership, SchoolRoleAssignment, GuardianStudentLink


class Command(BaseCommand):
    help = "Create the four-role presentation school in the dedicated gabayaral_demo database."

    @transaction.atomic
    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            if cursor.fetchone() != ("gabayaral_demo",):
                raise CommandError("This command requires the dedicated gabayaral_demo database.")
        if School.objects.exists():
            raise CommandError("Provisioning requires a fresh demo database with no schools.")
        members = {}
        demo = School.objects.create(name="Presentation Academy", code="PRESENTATION")
        for role in ("SCHOOL_ADMIN", "TEACHER", "STUDENT", "PARENT"):
            address = os.environ.get("DEMO_" + role + "_EMAIL", "").strip().lower()
            account = get_user_model().objects.select_for_update().filter(
                email=address, is_active=True, is_email_verified=True, registration_pending=False,
                is_staff=False, is_superuser=False).first()
            if (not account or not account.has_usable_password() or SchoolMembership.objects.filter(user=account).exists()
                    or PlatformRoleAssignment.objects.filter(user=account).exists()):
                raise CommandError("Each role needs a different verified, unassigned demo account: " + role)
            member = SchoolMembership.objects.create(school=demo, user=account, status="ACTIVE")
            SchoolRoleAssignment.objects.create(membership=member, role=role, is_active=True)
            members[role] = member
        grade = GradeLevelSpace.objects.create(school=demo, name="Grade 7")
        section = Section.objects.create(grade_level=grade, name="A")
        subject = Subject.objects.create(school=demo, name="Science", code="SCI")
        offering = SubjectOffering.objects.create(section=section, subject=subject)
        TeacherAssignment.objects.create(membership=members["TEACHER"], subject_offering=offering)
        placement = StudentSectionEnrollment.objects.create(membership=members["STUDENT"], section=section)
        StudentEnrollment.objects.create(section_enrollment=placement, subject_offering=offering)
        GuardianStudentLink.objects.create(guardian=members["PARENT"], section_enrollment=placement,
                                          relationship="Parent", verified_by=members["SCHOOL_ADMIN"])
        self.stdout.write("Created one fictional school, four memberships, one offering and one guardian link.")
