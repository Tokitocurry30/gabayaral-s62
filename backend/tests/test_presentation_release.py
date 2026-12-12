from datetime import timedelta
from unittest.mock import patch

from django.core.mail import EmailMessage
from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone

from academics import test_school_teacher_s52 as school
from assessments.models import ActivitySubmission
from communications.models import Notification
from config.resend_mail import ResendEmailBackend
from schools.models import GuardianStudentLink, SchoolMembership, SchoolRoleAssignment
from tests import test_s61_workspace_database as workspace


class PresentationWorkflowTests(TestCase):
    def test_academic_record_across_four_roles(self):
        school.SchoolTeacherWorkflowTests.setUpTestData()
        f = school.SchoolTeacherWorkflowTests()
        workspace.WorkspaceDatabaseTests.setUpTestData()
        parent = SchoolMembership.objects.create(school=f.school, user=workspace.WorkspaceDatabaseTests.users["PARENT"], status="ACTIVE")
        SchoolRoleAssignment.objects.create(membership=parent, role="PARENT", is_active=True)
        admin, teacher, student, guardian = [f.client_for(m.user) for m in (f.admin, f.teacher, f.student, parent)]
        def create(name, data, key):
            return f.post(admin, f.academic(name), data, 201)[key]["id"]
        grade = create("grade-levels", {"name":"Presentation grade"}, "grade_level")
        section = create("sections", {"grade_level_id":grade, "name":"Presentation section"}, "section")
        subject = create("subjects", {"name":"Presentation subject", "code":"MVP"}, "subject")
        offering = create("subject-offerings", {"subject_id":subject,"section_id":section}, "subject_offering")
        f.post(admin, f.academic("teacher-assignments"), {"membership_id":f.teacher.pk,"subject_offering_id":offering}, 201)
        placement = create("section-enrollments", {"membership_id":f.student.pk,"section_id":section}, "section_enrollment")
        enrollment = create("subject-enrollments", {"section_enrollment_id":placement,"subject_offering_id":offering}, "student_enrollment")
        link = GuardianStudentLink.objects.create(guardian=parent, section_enrollment_id=placement, relationship="Parent", verified_by=f.teacher)
        roster = teacher.get(f.academic(f"teacher/classes/{offering}/students")).json()["students"]
        self.assertEqual([row["enrollment_id"] for row in roster], [enrollment])
        base = "/api/assessments/"
        draft = f.post(teacher, base+"teacher/activities/", {"action":"DRAFT","title":"Presentation task","instructions":"Submit the example link.",
            "subject_offering_id":offering,"due_at":(timezone.now()+timedelta(days=1)).isoformat(),"max_score":20,
            "category":"ASSIGNMENT","allow_link":True,"allow_file":False}, 201)["activity"]
        key = draft["id"]
        def student_ids():
            return [r["id"] for r in student.get(base+"student/activities/").json()["activities"]]
        self.assertNotIn(key, student_ids())
        f.post(teacher, base+f"teacher/activities/{key}/publish/", {}, 200)
        self.assertIn(key, student_ids())
        f.post(student, base+f"student/activities/{key}/submit/", {"method":"LINK","activity_version_id":draft["activity_version_id"],
            "external_url":"https://example.org/fixture"}, 201)
        submission = ActivitySubmission.objects.get(activity_id=key,enrollment_id=enrollment)
        directory = teacher.get(base+f"teacher/activities/{key}/submissions/")
        self.assertEqual(directory.status_code,200)
        f.post(teacher,base+f"teacher/submissions/{submission.pk}/grade/",{"score":17,"feedback":"Private until released."},201)
        guardian_grades = f"/api/communications/parent/children/{link.pk}/grades/"
        self.assertEqual(guardian.get(guardian_grades).json()["grades"],[])
        f.post(teacher,base+f"teacher/submissions/{submission.pk}/release/",{"release_grade":True},200)
        self.assertEqual(student.get(base+"student/my-grades/").json()["grades"][0]["score"],17)
        result=guardian.get(guardian_grades).json()["grades"]
        self.assertEqual(result[0]["score"],17)
        self.assertNotIn("Private until released.",str(result))
        self.assertTrue(Notification.objects.filter(recipient=parent,event__event_type="ACTIVITY_GRADE_RELEASED").exists())


@override_settings(RESEND_API_KEY="synthetic", DEFAULT_FROM_EMAIL="sender@example.invalid")
class TransactionalProviderTests(SimpleTestCase):
    @patch("config.resend_mail.requests.post")
    def test_acceptance_and_provider_failure(self, post):
        result=post.return_value.__enter__.return_value
        result.status_code=200
        result.json.return_value={"id":"synthetic"}
        msg=EmailMessage("Verification","Synthetic body",to=["receiver@example.invalid"])
        backend=ResendEmailBackend()
        self.assertEqual(backend.send_messages([msg]),1)
        self.assertEqual(post.call_args.kwargs["json"]["to"],msg.to)
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        result.status_code=503
        with self.assertRaises(OSError):
            backend.send_messages([msg])
