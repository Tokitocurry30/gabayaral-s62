"""Integration tests: teacher/student academic APIs, using isolated fixtures."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone
from schools.models import School, SchoolMembership, SchoolRoleAssignment
from academics.models import (GradeLevelSpace, Section, Subject, SubjectOffering,
    TeacherAssignment, StudentSectionEnrollment, StudentEnrollment)
from assessments.models import (ActivitySubmission, ActivityVersion, GradeRecord, Quiz, QuizVersion,
    QuizQuestion, QuizQuestionOption, QuizAttempt, GradeReviewRequest)


class AcademicWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        school = cls.school = School.objects.create(name='S53 School', code='S53')
        grade = GradeLevelSpace.objects.create(school=school, name='Grade 7')
        section = Section.objects.create(grade_level=grade, name='A')
        subject = Subject.objects.create(school=school, name='Math', code='MATH')
        cls.offering = SubjectOffering.objects.create(section=section, subject=subject)
        for label, role in [('teacher','TEACHER'),('other_teacher','TEACHER'),('student','STUDENT'),('other_student','STUDENT')]:
            user = get_user_model().objects.create_user(email=f'{label}@s53.example.invalid', password='S53-test-only!Password42', is_active=True, is_email_verified=True, email_verified_at=timezone.now())
            member = SchoolMembership.objects.create(user=user, school=school, status='ACTIVE')
            SchoolRoleAssignment.objects.create(membership=member, role=role, is_active=True)
            setattr(cls, label, member)
            if role == 'STUDENT':
                placement = StudentSectionEnrollment.objects.create(membership=member, section=section)
                setattr(cls, label+'_enrollment', StudentEnrollment.objects.create(section_enrollment=placement, subject_offering=cls.offering))
        TeacherAssignment.objects.create(membership=cls.teacher, subject_offering=cls.offering)

    def client_for(self, member):
        c = Client()
        c.force_login(member.user)
        s = c.session
        s['active_school_id'] = self.school.pk
        s.save()
        return c

    def post(self, member, path, body, status, app='assessments'):
        r = self.client_for(member).post(f'/api/{app}/{path}/', body, content_type='application/json')
        self.assertEqual(r.status_code, status, r.content)
        return r.json()

    def get(self, member, path, status=200, app='assessments'):
        r = self.client_for(member).get(f'/api/{app}/{path}/')
        self.assertEqual(r.status_code, status, r.content)
        return r.json()

    def activity(self):
        return self.post(self.teacher, 'teacher/activities', {'title':'S53 Assignment', 'instructions':'Explain the algorithm.', 'subject_offering_id':self.offering.pk, 'due_at':(timezone.now()+timedelta(days=1)).isoformat(), 'max_score':20, 'category':'ASSIGNMENT', 'allow_link':True, 'allow_file':False}, 201)['activity']


    def test_activity_draft_is_hidden_until_published(self):

        response = self.post(
            self.teacher,
            "teacher/activities",
            {
                "action": "DRAFT",
                "title": "S62 Draft Activity",
                "instructions": "Draft instructions.",
                "subject_offering_id": self.offering.pk,
                "due_at": (
                    timezone.now() + timedelta(days=2)
                ).isoformat(),
                "max_score": 20,
                "category": "ASSIGNMENT",
                "allow_link": True,
                "allow_file": False,
            },
            201,
        )

        draft = response["activity"]

        self.assertEqual(
            draft["publication_status"],
            "DRAFT",
        )

        version = ActivityVersion.objects.get(
            pk=draft["activity_version_id"]
        )

        self.assertIsNone(version.published_at)

        teacher_records = self.get(
            self.teacher,
            "teacher/activities",
        )["activities"]

        self.assertTrue(
            any(item["id"] == draft["id"] for item in teacher_records)
        )

        student_records = self.get(
            self.student,
            "student/activities",
        )["activities"]

        self.assertFalse(
            any(item["id"] == draft["id"] for item in student_records)
        )

        tasks = self.get(self.student, "student/my-tasks")["tasks"]
        self.assertFalse(any(task["activity_id"] == draft["id"] for task in tasks))
        self.get(self.student, f"student/activities/{draft['id']}", 404)
        self.post(self.student, f"student/my-tasks/{draft['id']}/checklist", {"is_checked": True}, 404)

        # Another teacher must not be able to publish this draft.
        self.post(
            self.other_teacher,
            f"teacher/activities/{draft['id']}/publish",
            {},
            404,
        )

        # The authorized owner can publish it.
        self.post(
            self.teacher,
            f"teacher/activities/{draft['id']}/publish",
            {},
            200,
        )

        version.refresh_from_db()

        self.assertIsNotNone(version.published_at)

        student_records = self.get(
            self.student,
            "student/activities",
        )["activities"]

        self.assertTrue(
            any(item["id"] == draft["id"] for item in student_records)
        )

    def submission(self):
        a = self.activity()
        self.post(self.student, f"student/activities/{a['id']}/submit", {'method':'LINK','activity_version_id':a['activity_version_id'],'external_url':'https://example.com/work'}, 201)
        return ActivitySubmission.objects.get(activity_id=a['id'], enrollment=self.student_enrollment)

    def graded(self):
        s = self.submission()
        self.post(self.teacher, f'teacher/submissions/{s.pk}/grade', {'score':15,'feedback':'Review your explanation.'}, 201)
        return s, GradeRecord.objects.get(activity_submission=s)

    def grades(self, member=None):
        return self.get(member or self.student, 'student/my-grades')['grades']

    def test_announcement_publish_and_read(self):
        a = self.post(self.teacher,'teacher/announcements',{'title':'S53 notice','content':'Read this update.','subject_offering_ids':[self.offering.pk],'requires_parent_acknowledgment':False},201,'communications')['announcement']
        self.assertEqual(self.get(self.student,'student/announcements',app='communications')['unread_count'],1)
        self.post(self.student,f"student/announcements/{a['version_id']}/read",{},200,'communications')
        self.assertEqual(self.get(self.student,'student/announcements',app='communications')['unread_count'],0)
        self.assertEqual(self.get(self.other_student,'student/announcements',app='communications')['unread_count'],1)

    def test_activity_submit_and_duplicate(self):
        s = self.submission()
        v = s.versions.get()
        self.assertEqual(v.method,'LINK')
        self.post(self.student,f'student/activities/{s.activity_id}/submit',{'method':'LINK','activity_version_id':v.activity_version_id,'external_url':'https://example.com/again'},409)
        self.assertEqual(s.versions.count(),1)

    def test_revision_preserves_original(self):
        s = self.submission()
        v = s.versions.get()
        r = self.post(self.teacher,f'teacher/submissions/{s.pk}/revisions',{'reviewed_version_id':v.pk,'instructions':'Add an example.','due_at':(timezone.now()+timedelta(days=2)).isoformat()},201)['revision']
        self.post(self.student,f"student/submissions/{s.pk}/revisions/{r['id']}/respond",{'method':'LINK','activity_version_id':v.activity_version_id,'external_url':'https://example.com/revised'},201)
        self.assertEqual(s.versions.count(),2)
        v.refresh_from_db()
        self.assertEqual(v.external_url,'https://example.com/work')

    def test_grade_independent_release(self):
        s,g = self.graded()
        self.assertEqual(self.grades(),[])
        self.post(self.teacher,f'teacher/submissions/{s.pk}/release',{'release_feedback':True},200)
        row = self.grades()[0]
        self.assertIsNone(row['score'])
        self.assertEqual(row['feedback'],'Review your explanation.')
        self.post(self.teacher,f'teacher/submissions/{s.pk}/release',{'release_grade':True},200)
        self.assertEqual(self.grades()[0]['score'],15)
        self.assertEqual(self.grades(self.other_student),[])

    def test_unassigned_teacher_cannot_grade(self):
        s = self.submission()
        self.post(self.other_teacher,f'teacher/submissions/{s.pk}/grade',{'score':20},404)
        self.assertFalse(GradeRecord.objects.filter(activity_submission=s).exists())

    def test_grade_review_and_correction(self):
        s,g = self.graded()
        self.post(self.teacher,f'teacher/submissions/{s.pk}/release',{'release_grade':True},200)
        case = self.post(self.student,'student/grade-reviews',{'grade_record_id':g.pk,'reason':'Please check rubric.'},201)
        self.post(self.teacher,f"teacher/grade-reviews/{case['id']}/resolve",{'response':'Rubric checked.'},200)
        self.assertEqual(GradeReviewRequest.objects.get(pk=case['id']).status,'RESOLVED')
        self.post(self.teacher,f'teacher/grade-records/{g.pk}/correct',{'score':18,'reason':'Rubric correction','withhold_grade':True},200)
        g.refresh_from_db()
        self.assertEqual(g.score,18)
        self.assertIsNone(g.grade_released_at)
        self.assertTrue(g.history.exists())
        self.assertEqual(self.grades(),[])

    def quiz(self):
        # Published fixture isolates attempt workflow from quiz creation API.
        now=timezone.now()
        q=Quiz.objects.create(author=self.teacher,subject_offering=self.offering,status='PUBLISHED')
        v=QuizVersion.objects.create(quiz=q,title='S53 Quiz',available_from=now-timedelta(minutes=1),available_until=now+timedelta(hours=1),duration_minutes=20,max_attempts=1,published_at=now)
        question=QuizQuestion.objects.create(version=v,question_text='2+2?',question_type='MULTIPLE_CHOICE',points=2,position=1)
        option=QuizQuestionOption.objects.create(question=question,option_text='4',position=1,is_correct=True)
        QuizQuestionOption.objects.create(question=question,option_text='5',position=2,is_correct=False)
        return v,question,option

    def test_quiz_save_resume_submit_release(self):
        v,q,o=self.quiz()
        path=f'student/quizzes/{v.pk}/start'
        body={'enrollment_id':self.student_enrollment.pk}
        a=self.post(self.student,path,body,201)['attempt']
        pk=a['attempt_id']
        self.assertNotIn('is_correct',a['questions'][0]['options'][0])
        self.post(self.student,f'student/quiz-attempts/{pk}/save',{'answers':[{'question_id':q.pk,'selected_option_ids':[o.pk]}]},200)
        resumed=self.post(self.student,path,body,200)['attempt']
        self.assertEqual(resumed['attempt_id'],pk)
        self.assertEqual(resumed['saved_answers'][0]['selected_option_ids'],[o.pk])
        self.post(self.student,f'student/quiz-attempts/{pk}/submit',{'answers':[]},200)
        self.assertEqual(QuizAttempt.objects.get(pk=pk).score,2)
        self.assertEqual(self.grades(),[])
        self.post(self.teacher,f'teacher/quiz-attempts/{pk}/release',{'release_grade':True},200)
        self.assertEqual(self.grades()[0]['score'],2)
        self.post(self.student,path,body,409)

    def test_other_student_cannot_access_attempt(self):
        v,q,o=self.quiz()
        a=self.post(self.student,f'student/quizzes/{v.pk}/start',{'enrollment_id':self.student_enrollment.pk},201)['attempt']
        self.get(self.other_student,f"student/quiz-attempts/{a['attempt_id']}",404)
        self.post(self.other_student,f"student/quiz-attempts/{a['attempt_id']}/save",{'answers':[{'question_id':q.pk,'selected_option_ids':[o.pk]}]},404)

    def test_future_releases_hidden_from_student_submission_and_attempt(self):
        submission, grade = self.graded()
        future = timezone.now() + timedelta(days=1)
        GradeRecord.objects.filter(pk=grade.pk).update(
            grade_released_at=future, feedback_released_at=future,
        )
        activities = self.get(self.student, "student/activities")["activities"]
        receipt = next(row["submission"] for row in activities if row["id"] == submission.activity_id)
        self.assertIsNone(receipt["score"])
        self.assertIsNone(receipt["feedback"])
        self.assertEqual(receipt["status"], "SUBMITTED")

        version, question, option = self.quiz()
        attempt = self.post(self.student, f"student/quizzes/{version.pk}/start",
                            {"enrollment_id": self.student_enrollment.pk}, 201)["attempt"]
        attempt_id = attempt["attempt_id"]
        answers = [{"question_id": question.pk, "selected_option_ids": [option.pk]}]
        self.post(self.student, f"student/quiz-attempts/{attempt_id}/submit", {"answers": answers}, 200)
        QuizAttempt.objects.filter(pk=attempt_id).update(grade_released_at=future, feedback_released_at=future)
        row = self.get(self.student, "student/quiz-attempts")["attempts"][0]
        self.assertFalse(row["grade_released"])
        self.assertFalse(row["feedback_released"])
        self.assertIsNone(row["score"])
        self.assertIsNone(row["feedback"])

    def test_school_admin_bulletin_reaches_students_without_an_offering(self):
        admin_user = get_user_model().objects.create_user(email="admin@bulletin.example.invalid")
        admin = SchoolMembership.objects.create(user=admin_user, school=self.school, status="ACTIVE")
        SchoolRoleAssignment.objects.create(membership=admin, role="SCHOOL_ADMIN", is_active=True)
        path = "/api/communications/school-admin/bulletins/"
        payload = {"title": "Library hours", "content": "Library opens at eight."}
        admin_client = self.client_for(admin)
        self.assertEqual(admin_client.get("/pages/school-admin/announcements.html").status_code, 200)
        for member in (self.teacher, self.student):
            client = self.client_for(member)
            self.assertEqual(client.post(path, payload, content_type="application/json").status_code, 403)
            self.assertEqual(client.get("/pages/school-admin/announcements.html").status_code, 403)
        published = admin_client.post(path, payload, content_type="application/json")
        self.assertEqual(published.status_code, 201)
        pk = published.json()["id"]
        self.student_enrollment.is_active = False
        self.student_enrollment.save(update_fields=["is_active"])
        student = self.client_for(self.student)
        feed = "/api/communications/student/bulletins/"
        self.assertEqual(student.get(feed).json()["announcements"][0]["content"], payload["content"])
        self.assertEqual(student.post(f"{feed}{pk}/read/").status_code, 200)
        self.assertEqual(student.get(feed).json()["unread_count"], 0)
        self.assertEqual(self.client_for(self.other_student).get(feed).json()["unread_count"], 1)

        school = School.objects.create(name="Separate School", code="BUL2")
        member = SchoolMembership.objects.create(user=self.student.user, school=school, status="ACTIVE")
        SchoolRoleAssignment.objects.create(membership=member, role="STUDENT", is_active=True)
        session = student.session
        session["active_school_id"] = school.pk
        session.save()
        self.assertEqual(student.get(feed).json()["announcements"], [])
        self.assertEqual(student.post(f"{feed}{pk}/read/").status_code, 404)

    def test_student_grade_changes_only_after_independent_releases(self):
        submission, grade = self.graded()
        release = f"teacher/submissions/{submission.pk}/release"
        correct = f"teacher/grade-records/{grade.pk}/correct"
        history = f"student/my-grades/{grade.pk}/changes"
        self.get(self.student, history, 404)
        self.post(self.teacher, release, {"release_grade": True, "release_feedback": True}, 200)
        self.assertEqual(self.get(self.student, history)["changes"], [])
        self.post(self.teacher, correct, {"score": 11, "feedback": "Unreleased draft",
                  "reason": "Private Teacher note", "withhold_grade": True, "withhold_feedback": True}, 200)
        self.get(self.student, history, 404)
        self.post(self.teacher, correct, {"score": 18, "feedback": "New public feedback",
                  "reason": "Second private note"}, 200)
        self.post(self.teacher, release, {"release_grade": True}, 200)
        rows = self.get(self.student, history)["changes"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(rows[0]), {"field", "previous", "value", "released_at"})
        self.assertEqual((rows[0]["field"], rows[0]["previous"], rows[0]["value"]), ("score", 15, 18))
        self.post(self.teacher, release, {"release_feedback": True}, 200)
        rows = self.get(self.student, history)["changes"]
        self.assertEqual(len(rows), 2)
        feedback = next(row for row in rows if row["field"] == "feedback")
        self.assertEqual(feedback["previous"], "Review your explanation.")
        self.assertEqual(feedback["value"], "New public feedback")
        self.assertNotIn("note", str(rows).lower())
        self.assertNotIn("Unreleased draft", str(rows))
        self.get(self.other_student, history, 404)
        self.get(self.teacher, history, 403)
