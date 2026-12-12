from django.contrib.auth import get_user_model
from django.test import TestCase
from schools.models import School, SchoolMembership, SchoolRoleAssignment
from academics.models import GradeLevelSpace, Section, Subject, SubjectOffering, TeacherAssignment


class SchoolAdminWorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = School.objects.create(name="Test school", code="SAW")
        cls.other = School.objects.create(name="Other school", code="OTH")
        for label, role in [("admin","SCHOOL_ADMIN"),("teacher","TEACHER"),("replacement","TEACHER")]:
            user = get_user_model().objects.create_user(email=label+"@workspace.example.invalid")
            member = SchoolMembership.objects.create(user=user, school=cls.school, status="ACTIVE")
            SchoolRoleAssignment.objects.create(membership=member, role=role, is_active=True)
            setattr(cls,label,member)
        grade = GradeLevelSpace.objects.create(school=cls.school,name="Grade 8")
        cls.section = Section.objects.create(grade_level=grade,name="East")
        cls.subject = Subject.objects.create(school=cls.school,name="Art",code="ART")
        cls.offering = SubjectOffering.objects.create(subject=cls.subject,section=cls.section)

    def setUp(self):
        self.client.force_login(self.admin.user)
        session=self.client.session
        session["active_school_id"]=self.school.pk
        session.save()

    def test_profile_cannot_redirect_update_to_another_school(self):
        url="/api/auth/school-admin/profile/"
        result=self.client.patch(url,{"name":"Changed","school_id":self.other.pk},content_type="application/json")
        self.assertEqual(result.status_code,400)
        self.assertEqual(self.client.patch(url,{"name":"New school name"},content_type="application/json").status_code,200)
        self.other.refresh_from_db()
        self.assertEqual(self.other.name,"Other school")

    def test_teacher_replacement_preserves_history_and_blocks_offering_edit(self):
        assignment=TeacherAssignment.objects.create(membership=self.teacher,subject_offering=self.offering)
        result=self.client.post("/api/auth/school-admin/replace-teacher/",
            {"id":assignment.pk,"membership_id":self.replacement.pk,"reason":"New term"},content_type="application/json")
        self.assertEqual(result.status_code,200)
        assignment.refresh_from_db()
        self.assertFalse(assignment.is_active)
        self.assertTrue(TeacherAssignment.objects.filter(subject_offering=self.offering,membership=self.replacement,is_active=True).exists())
        result=self.client.post("/api/auth/school-admin/edit-offering/",
            {"id":self.offering.pk,"section_id":self.section.pk,"subject_id":self.subject.pk,"reason":"Linked offering"},content_type="application/json")
        self.assertEqual(result.status_code,409)
