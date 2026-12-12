"""Integration tests: teacher/student academic APIs, using isolated fixtures."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone
from schools.models import School, SchoolMembership, SchoolRoleAssignment, GuardianStudentLink
from communications.models import ParentAcknowledgment, Notification
from academics.models import (GradeLevelSpace, Section, Subject, SubjectOffering,
    TeacherAssignment, StudentSectionEnrollment, StudentEnrollment)
from assessments.models import (ActivitySubmission, GradeRecord)


class FamilyWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        school = cls.school = School.objects.create(name='S53 School', code='S53')
        grade = GradeLevelSpace.objects.create(school=school, name='Grade 7')
        section = Section.objects.create(grade_level=grade, name='A')
        subject = Subject.objects.create(school=school, name='Math', code='MATH')
        cls.offering = SubjectOffering.objects.create(section=section, subject=subject)
        for label, role in [('teacher','TEACHER'),('other_teacher','TEACHER'),('student','STUDENT'),('other_student','STUDENT'),('parent','PARENT'),('other_parent','PARENT')]:
            user = get_user_model().objects.create_user(email=f'{label}@s53.example.invalid', password='S53-test-only!Password42', is_active=True, is_email_verified=True, email_verified_at=timezone.now())
            member = SchoolMembership.objects.create(user=user, school=school, status='ACTIVE')
            SchoolRoleAssignment.objects.create(membership=member, role=role, is_active=True)
            setattr(cls, label, member)
            if role == 'STUDENT':
                placement = StudentSectionEnrollment.objects.create(membership=member, section=section)
                setattr(cls, label+'_enrollment', StudentEnrollment.objects.create(section_enrollment=placement, subject_offering=cls.offering))
        TeacherAssignment.objects.create(membership=cls.teacher, subject_offering=cls.offering)
        cls.link = GuardianStudentLink.objects.create(guardian=cls.parent,
            section_enrollment=cls.student_enrollment.section_enrollment,
            relationship='Parent', verified_by=cls.teacher)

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

    def parent_get(self, suffix, member=None, status=200):
        return self.get(member or self.parent, f'parent/children/{self.link.pk}/{suffix}', status, 'communications')

    def notice(self):
        return self.post(self.teacher, 'teacher/announcements', {
            'title':'Family notice', 'content':'Please confirm receipt.',
            'subject_offering_ids':[self.offering.pk], 'requires_parent_acknowledgment':True
        }, 201, 'communications')['announcement']['version_id']

    def test_acknowledgment_is_independent_and_idempotent(self):
        version = self.notice()
        self.post(self.student, f'student/announcements/{version}/read', {}, 200, 'communications')
        self.assertFalse(ParentAcknowledgment.objects.filter(version_id=version).exists())
        path = f'parent/children/{self.link.pk}/announcements/{version}/acknowledge'
        self.post(self.parent, path, {}, 201, 'communications')
        self.post(self.parent, path, {}, 200, 'communications')
        self.assertEqual(ParentAcknowledgment.objects.filter(version_id=version, guardian_link=self.link).count(), 1)
        self.assertEqual(self.get(self.other_student, 'student/announcements', app='communications')['unread_count'], 1)

    def test_unrelated_parent_cannot_acknowledge(self):
        version = self.notice()
        self.post(self.other_parent, f'parent/children/{self.link.pk}/announcements/{version}/acknowledge', {}, 404, 'communications')
        self.assertFalse(ParentAcknowledgment.objects.filter(version_id=version).exists())

    def test_activity_release_across_roles(self):
        submission, record = self.graded()
        self.assertEqual(self.grades(), [])
        self.assertEqual(self.parent_get('grades')['grades'], [])
        self.post(self.teacher, f'teacher/submissions/{submission.pk}/release', {'release_feedback':True}, 200)
        for row in (self.grades()[0], self.parent_get('grades')['grades'][0]):
            self.assertIsNone(row['score'])
            self.assertEqual(row['feedback'], 'Review your explanation.')
        self.post(self.teacher, f'teacher/submissions/{submission.pk}/release', {'release_grade':True}, 200)
        self.assertEqual(self.grades()[0]['score'], 15)
        self.assertEqual(self.parent_get('grades')['grades'][0]['score'], 15)
        self.parent_get('grades', self.other_parent, 404)

    def test_correction_rewithholds_parent_score(self):
        submission, record = self.graded()
        self.post(self.teacher, f'teacher/submissions/{submission.pk}/release', {'release_grade':True}, 200)
        self.assertEqual(self.parent_get('grades')['grades'][0]['score'], 15)
        self.post(self.teacher, f'teacher/grade-records/{record.pk}/correct', {'score':18,'reason':'Rubric correction','withhold_grade':True}, 200)
        self.assertEqual(self.parent_get('grades')['grades'], [])
        self.post(self.teacher, f'teacher/submissions/{submission.pk}/release', {'release_grade':True}, 200)
        self.assertEqual(self.parent_get('grades')['grades'][0]['score'], 18)

    def test_parent_notification_delivery_and_revocation(self):
        submission, record = self.graded()
        self.post(self.teacher, f'teacher/submissions/{submission.pk}/release', {'release_grade':True}, 200)
        receipts = Notification.objects.filter(recipient=self.parent, recipient_role='PARENT', event__grade_record=record, event__event_type='ACTIVITY_GRADE_RELEASED')
        self.assertEqual(receipts.count(), 1)
        pk = receipts.get().pk
        inbox = self.get(self.parent,'parent/notifications',app='communications')['notifications']
        row = next(r for r in inbox if r['id']==pk)
        self.assertNotIn('grade_record_id', row)
        self.assertNotIn('score', row)
        self.assertNotIn('Review your explanation.', str(row))
        self.post(self.teacher, f'teacher/submissions/{submission.pk}/release', {'release_grade':True}, 200)
        self.assertEqual(receipts.count(), 1)
        GuardianStudentLink.objects.filter(pk=self.link.pk).update(is_active=False)
        self.parent_get('grades', status=404)
        inbox = self.get(self.parent,'parent/notifications',app='communications')['notifications']
        self.assertNotIn(pk, [r['id'] for r in inbox])

    def test_parent_cannot_submit_for_child(self):
        a = self.activity()
        self.post(self.parent, f"student/activities/{a['id']}/submit", {'method':'LINK','activity_version_id':a['activity_version_id'],'external_url':'https://example.com/parent'}, 403)
        self.assertFalse(ActivitySubmission.objects.filter(activity_id=a['id']).exists())
