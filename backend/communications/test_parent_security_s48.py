"""Run only via Django's test runner, against its isolated test database."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase, RequestFactory
from django.urls import resolve
from django.utils import timezone
from datetime import timedelta
import json
from schools.models import School, SchoolMembership, SchoolRoleAssignment, GuardianStudentLink
from academics.models import GradeLevelSpace, Section, Subject, SubjectOffering, StudentSectionEnrollment, StudentEnrollment
from assessments.models import Activity, ActivitySubmission, GradeRecord
from communications.models import Notification, NotificationEvent


class ParentSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = School.objects.create(name='Security test school', code='S48TEST')
        cls.other_school = School.objects.create(name='Other school', code='S48OTHER')
        def member(email, role, school=cls.school):
            user = get_user_model().objects.create(email=email, is_active=True, is_email_verified=True)
            m = SchoolMembership.objects.create(user=user, school=school, status='ACTIVE')
            SchoolRoleAssignment.objects.create(membership=m, role=role, is_active=True)
            return m
        cls.parent = member('parent-s48@example.invalid', 'PARENT')
        cls.other_parent = member('other-s48@example.invalid', 'PARENT')
        cls.student = member('student-s48@example.invalid', 'STUDENT')
        cls.teacher = member('teacher-s48@example.invalid', 'TEACHER')
        level = GradeLevelSpace.objects.create(school=cls.school, name='Grade 7')
        section = Section.objects.create(grade_level=level, name='A')
        subject = Subject.objects.create(school=cls.school, name='Math', code='MATH')
        offering = SubjectOffering.objects.create(section=section, subject=subject)
        placement = StudentSectionEnrollment.objects.create(membership=cls.student, section=section)
        enrollment = StudentEnrollment.objects.create(section_enrollment=placement, subject_offering=offering)
        cls.link = GuardianStudentLink.objects.create(guardian=cls.parent, section_enrollment=placement, relationship='Parent', verified_by=cls.teacher)
        activity = Activity.objects.create(author=cls.teacher, subject_offering=offering, title='Test activity', instructions='Test', due_at=timezone.now()+timedelta(days=1), max_score=50)
        submission = ActivitySubmission.objects.create(activity=activity, enrollment=enrollment, answer='PRIVATE ANSWER')
        cls.grade = GradeRecord.objects.create(enrollment=enrollment, activity_submission=submission, graded_by=cls.teacher, score=42, max_score=50, feedback='PRIVATE FEEDBACK')

    def call(self, member=None, school=None, suffix='grades/', path=None):
        path = path or f'/api/communications/parent/children/{self.link.pk}/{suffix}'
        request = RequestFactory().get(path)
        request.user = member.user if member else AnonymousUser()
        request.session = {'active_school_id': (school or self.school).pk}
        match = resolve(path)
        return match.func(request, *match.args, **match.kwargs)

    def grades(self):
        response = self.call(self.parent)
        self.assertEqual(response.status_code, 200)
        return json.loads(response.content)['grades']

    def test_anonymous_denied(self):
        self.assertEqual(self.call().status_code, 401)

    def test_wrong_role_denied(self):
        self.assertEqual(self.call(self.student).status_code, 403)

    def test_unrelated_guardian_denied(self):
        self.assertEqual(self.call(self.other_parent).status_code, 404)

    def test_wrong_school_denied(self):
        self.assertEqual(self.call(self.parent, self.other_school).status_code, 403)

    def test_revoked_link_denied(self):
        GuardianStudentLink.objects.filter(pk=self.link.pk).update(is_active=False)
        self.assertEqual(self.call(self.parent).status_code, 404)

    def test_withheld_grade_excluded(self):
        self.assertEqual(self.grades(), [])

    def test_grade_only(self):
        GradeRecord.objects.filter(pk=self.grade.pk).update(grade_released_at=timezone.now())
        row, = self.grades()
        self.assertEqual(row['score'], 42)
        self.assertFalse(row['feedback_released'])
        self.assertNotIn('PRIVATE FEEDBACK', json.dumps(row))
        for key in ('submission_id', 'attempt_id', 'answer', 'attachments'):
            self.assertNotIn(key, row)

    def test_feedback_only(self):
        GradeRecord.objects.filter(pk=self.grade.pk).update(feedback_released_at=timezone.now())
        row, = self.grades()
        self.assertIsNone(row['score'])
        self.assertEqual(row['feedback'], 'PRIVATE FEEDBACK')

    def test_rewithheld_grade_excluded(self):
        GradeRecord.objects.filter(pk=self.grade.pk).update(grade_released_at=timezone.now())
        self.assertEqual(len(self.grades()), 1)
        GradeRecord.objects.filter(pk=self.grade.pk).update(grade_released_at=None)
        self.assertEqual(self.grades(), [])

    def test_notification_role_and_revocation(self):
        from communications.parent_notification_service import parent_notifications
        GradeRecord.objects.filter(pk=self.grade.pk).update(grade_released_at=timezone.now())
        event = NotificationEvent.objects.create(school=self.school, event_type='ACTIVITY_GRADE_RELEASED', grade_record=self.grade, title='Test release', message='Test', idempotency_key='s48-test-release')
        parent_receipt = Notification.objects.create(event=event, recipient=self.parent, recipient_role='PARENT')
        Notification.objects.create(event=event, recipient=self.parent, recipient_role='STUDENT')
        self.assertEqual(list(parent_notifications(self.parent).values_list('pk', flat=True)), [parent_receipt.pk])
        GuardianStudentLink.objects.filter(pk=self.link.pk).update(is_active=False)
        self.assertFalse(parent_notifications(self.parent).exists())
