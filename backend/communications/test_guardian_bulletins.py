from django.contrib.auth import get_user_model
from django.test import TestCase
from schools.models import School, SchoolMembership, SchoolRoleAssignment
from .models import SchoolBulletin


class GuardianBulletinTests(TestCase):
    def test_only_explicit_family_audience_in_selected_school(self):
        guardian = get_user_model().objects.create_user(email="guardian@audience.example.invalid")
        schools = [School.objects.create(name=label, code=label) for label in ("G1", "G2")]
        for school in schools:
            parent = SchoolMembership.objects.create(user=guardian, school=school, status="ACTIVE")
            SchoolRoleAssignment.objects.create(membership=parent, role="PARENT", is_active=True)
            author = get_user_model().objects.create_user(email=f"{school.code}@audience.example.invalid")
            admin = SchoolMembership.objects.create(user=author, school=school, status="ACTIVE")
            SchoolRoleAssignment.objects.create(membership=admin, role="SCHOOL_ADMIN", is_active=True)
            for public in (False, True):
                SchoolBulletin.objects.create(school=school, author=admin, title=school.name,
                                              content="Family" if public else "Students", include_guardians=public)
        path = "/api/communications/parent/bulletins/"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.client.force_login(guardian)
        for school in schools:
            session = self.client.session
            session["active_school_id"] = school.pk
            session.save()
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([(item["title"], item["content"]) for item in response.json()["announcements"]],
                             [(school.name, "Family")])
