"""School administration and teacher workflow integration tests."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from schools.models import School, SchoolMembership, SchoolRoleAssignment
from academics.models import GradeLevelSpace, Section, Subject, SubjectOffering, TeacherAssignment, StudentEnrollment


@override_settings(ALLOW_DEMO_INVITATION_ACCEPTANCE=False)
class SchoolTeacherWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = School.objects.create(name='S52 School', code='S52A')
        cls.other = School.objects.create(name='S52 Other', code='S52B')
        for label, role, school in [('admin','SCHOOL_ADMIN',cls.school), ('teacher','TEACHER',cls.school), ('student','STUDENT',cls.school), ('outsider','STUDENT',cls.other)]:
            user = get_user_model().objects.create_user(email=f'{label}@s52.example.invalid', password='S52-test-only!Password42', is_active=True, is_email_verified=True, email_verified_at=timezone.now())
            member = SchoolMembership.objects.create(user=user, school=school, status='ACTIVE')
            SchoolRoleAssignment.objects.create(membership=member, role=role, is_active=True)
            setattr(cls, label, member)
        cls.invitee = get_user_model().objects.create_user(email='invitee@s52.example.invalid', password='S52-test-only!Password42', is_active=True, is_email_verified=True, email_verified_at=timezone.now())
        for label, school in [('local',cls.school), ('foreign',cls.other)]:
            grade = GradeLevelSpace.objects.create(school=school,name='Grade 7')
            section = Section.objects.create(grade_level=grade,name='A')
            subject = Subject.objects.create(school=school,name='Mathematics',code='MATH')
            offering = SubjectOffering.objects.create(section=section,subject=subject)
            setattr(cls,label+'_grade',grade)
            setattr(cls,label+'_section',section)
            setattr(cls,label+'_subject',subject)
            setattr(cls,label+'_offering',offering)

    def client_for(self, user):
        c=Client()
        c.force_login(user)
        session=c.session
        session['active_school_id']=self.school.pk
        session.save()
        return c

    def post(self, client, endpoint, payload, expected):
        response=client.post(endpoint,payload,content_type='application/json')
        self.assertEqual(response.status_code,expected,response.content)
        return response.json()

    def academic(self, endpoint):
        return '/api/academics/'+endpoint+'/'

    def test_create_academic_structure(self):
        c=self.client_for(self.admin.user)
        grade=self.post(c,self.academic('grade-levels'),{'name':'Grade 8'},201)['grade_level']['id']
        section=self.post(c,self.academic('sections'),{'name':'B','grade_level_id':grade},201)['section']['id']
        subject=self.post(c,self.academic('subjects'),{'name':'Science','code':'SCI'},201)['subject']['id']
        offering=self.post(c,self.academic('subject-offerings'),{'section_id':section,'subject_id':subject},201)['subject_offering']['id']
        self.assertTrue(SubjectOffering.objects.filter(pk=offering,section__grade_level__school=self.school,subject__school=self.school).exists())

    def test_duplicate_grade_rejected(self):
        self.post(self.client_for(self.admin.user),self.academic('grade-levels'),{'name':'Grade 7'},409)

    def test_teacher_cannot_create_academic_structure(self):
        self.post(self.client_for(self.teacher.user),self.academic('grade-levels'),{'name':'Grade 8'},403)
        self.assertFalse(GradeLevelSpace.objects.filter(school=self.school,name='Grade 8').exists())

    def test_admin_cannot_create_foreign_section(self):
        self.post(self.client_for(self.admin.user),self.academic('sections'),{'name':'B','grade_level_id':self.foreign_grade.pk},404)

    def test_cross_school_offering_rejected(self):
        self.post(self.client_for(self.admin.user),self.academic('subject-offerings'),{'section_id':self.local_section.pk,'subject_id':self.foreign_subject.pk},404)

    def test_admin_grade_list_is_school_scoped(self):
        response=self.client_for(self.admin.user).get(self.academic('grade-levels'))
        self.assertEqual(response.status_code,200)
        self.assertEqual({r['id'] for r in response.json()['grade_levels']},{self.local_grade.pk})

    def test_assignment_enrollment_and_roster(self):
        c=self.client_for(self.admin.user)
        self.post(c,self.academic('teacher-assignments'),{'membership_id':self.teacher.pk,'subject_offering_id':self.local_offering.pk},201)
        placement=self.post(c,self.academic('section-enrollments'),{'membership_id':self.student.pk,'section_id':self.local_section.pk},201)['section_enrollment']['id']
        enrollment=self.post(c,self.academic('subject-enrollments'),{'section_enrollment_id':placement,'subject_offering_id':self.local_offering.pk},201)['student_enrollment']['id']
        t=self.client_for(self.teacher.user)
        response=t.get(self.academic(f'teacher/classes/{self.local_offering.pk}/students'))
        self.assertEqual(response.status_code,200)
        self.assertEqual({r['enrollment_id'] for r in response.json()['students']},{enrollment})
        StudentEnrollment.objects.filter(pk=enrollment).update(is_active=False)
        self.assertEqual(t.get(self.academic(f'teacher/classes/{self.local_offering.pk}/students')).json()['students'],[])

    def test_unassigned_teacher_roster_denied(self):
        t=self.client_for(self.teacher.user)
        for offering in (self.local_offering,self.foreign_offering):
            self.assertEqual(t.get(self.academic(f'teacher/classes/{offering.pk}/students')).status_code,403)

    def test_foreign_student_placement_denied(self):
        self.post(self.client_for(self.admin.user),self.academic('section-enrollments'),{'membership_id':self.outsider.pk,'section_id':self.local_section.pk},404)

    def invite(self):
        return self.post(self.client_for(self.admin.user),'/api/auth/school-admin/teacher-invitations/',{'email':self.invitee.email,'subject_offering_ids':[self.local_offering.pk]},201)['invitation_code']

    def test_invitation_acceptance_and_replay(self):
        code=self.invite()
        c=self.client_for(self.invitee)
        self.post(c,'/api/auth/teacher-invitations/accept/',{'invitation_code':code},200)
        self.assertTrue(TeacherAssignment.objects.filter(membership__user=self.invitee,membership__school=self.school,subject_offering=self.local_offering,is_active=True).exists())
        self.post(c,'/api/auth/teacher-invitations/accept/',{'invitation_code':code},409)

    def test_invitation_wrong_account(self):
        code=self.invite()
        self.post(self.client_for(self.student.user),'/api/auth/teacher-invitations/accept/',{'invitation_code':code},404)
        self.assertFalse(TeacherAssignment.objects.filter(membership=self.student).exists())

    def test_invitation_foreign_offering_denied(self):
        self.post(self.client_for(self.admin.user),'/api/auth/school-admin/teacher-invitations/',{'email':self.invitee.email,'subject_offering_ids':[self.foreign_offering.pk]},403)

    def test_invitation_mail_uses_only_recorded_recipient_and_committed_code(self):
        from django.core import mail
        from schools.models import TeacherInvitation

        client = self.client_for(self.admin.user)
        path = "/api/auth/school-admin/teacher-invitations/"
        body = {"email": self.invitee.email.upper(), "subject_offering_ids": [self.local_offering.pk],
                "send_email": True, "cc": ["ignored@example.invalid"]}
        with self.settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}):
            with self.captureOnCommitCallbacks(execute=True):
                result = self.post(client, path, body, 201)
                self.assertEqual(len(mail.outbox), 0)
            self.assertEqual(len(mail.outbox), 1)
            message = mail.outbox[0]
            invitation = TeacherInvitation.objects.get(school=self.school, email=self.invitee.email)
            self.assertEqual(message.recipients(), [invitation.email])
            self.assertIn(result["invitation_code"], message.body)
            self.assertNotEqual(invitation.token_hash, result["invitation_code"])
            with self.captureOnCommitCallbacks(execute=True):
                self.post(client, path, body, 409)
            self.assertEqual(len(mail.outbox), 1)
            accept = "/api/auth/teacher-invitations/accept/"
            recipient = self.client_for(self.invitee)
            self.post(recipient, accept, {"invitation_code":result["invitation_code"]}, 200)
            self.post(recipient, accept, {"invitation_code":result["invitation_code"]}, 409)

    def test_manual_and_rolled_back_invitations_send_no_mail(self):
        from django.core import mail
        from django.db import transaction

        client = self.client_for(self.admin.user)
        path = "/api/auth/school-admin/teacher-invitations/"
        body = {"email": self.invitee.email, "subject_offering_ids": [self.local_offering.pk]}
        with self.settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}):
            with self.captureOnCommitCallbacks(execute=True):
                with transaction.atomic():
                    self.post(client, path, dict(body, send_email=True), 201)
                    transaction.set_rollback(True)
                result = self.post(client, path, body, 201)
            self.assertEqual(result["email_delivery"], "manual")
            self.assertEqual(len(mail.outbox), 0)
