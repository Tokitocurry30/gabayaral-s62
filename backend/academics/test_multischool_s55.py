"""Multi-school isolation and database constraints; isolated Django test DB only."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase
from django.utils import timezone
from schools.models import School, SchoolMembership, SchoolRoleAssignment, GuardianStudentLink
from academics.models import GradeLevelSpace, Section, Subject, SubjectOffering, TeacherAssignment, StudentSectionEnrollment, StudentEnrollment
from assessments.models import Activity, ActivitySubmission, GradeRecord
from communications.models import Notification, NotificationEvent


class MultiSchoolIntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.users = {role: User.objects.create_user(email=f'{role.lower()}@s55.example.invalid', password='S55-test-only!Password42', is_active=True, is_email_verified=True, email_verified_at=timezone.now()) for role in ('STUDENT','TEACHER','PARENT')}
        cls.data = {}
        for key in ('A','B'):
            school = School.objects.create(name=f'S55 {key}', code=f'S55{key}')
            grade = GradeLevelSpace.objects.create(school=school,name='Grade 7')
            section = Section.objects.create(grade_level=grade,name='A')
            subject = Subject.objects.create(school=school,name='Math',code='MATH')
            offering = SubjectOffering.objects.create(section=section,subject=subject)
            members = {}
            for role,user in cls.users.items():
                member = SchoolMembership.objects.create(user=user,school=school,status='ACTIVE')
                SchoolRoleAssignment.objects.create(membership=member,role=role,is_active=True)
                members[role] = member
            TeacherAssignment.objects.create(membership=members['TEACHER'],subject_offering=offering)
            placement = StudentSectionEnrollment.objects.create(membership=members['STUDENT'],section=section)
            enrollment = StudentEnrollment.objects.create(section_enrollment=placement,subject_offering=offering)
            link = GuardianStudentLink.objects.create(guardian=members['PARENT'],section_enrollment=placement,relationship='Parent',verified_by=members['TEACHER'])
            activity = Activity.objects.create(author=members['TEACHER'],subject_offering=offering,title=f'Private {key}',instructions='Test fixture',due_at=timezone.now()+timedelta(days=1),max_score=20)
            submission = ActivitySubmission.objects.create(activity=activity,enrollment=enrollment,answer='Test')
            record = GradeRecord.objects.create(enrollment=enrollment,activity_submission=submission,graded_by=members['TEACHER'],score=15,max_score=20,grade_released_at=timezone.now())
            event = NotificationEvent.objects.create(school=school,event_type='ACTIVITY',title=f'Event {key}',message='Test',idempotency_key=f's55-{key}',activity=activity)
            receipt = Notification.objects.create(event=event,recipient=members['STUDENT'],recipient_role='STUDENT')
            cls.data[key] = dict(school=school,members=members,offering=offering,placement=placement,enrollment=enrollment,link=link,activity=activity,submission=submission,record=record,event=event,receipt=receipt)

    def client_for(self,role,key):
        c=Client()
        c.force_login(self.users[role])
        s=c.session
        s['active_school_id']=self.data[key]['school'].pk
        s.save()
        return c

    def get(self,role,key,path,status=200):
        r=self.client_for(role,key).get(path)
        self.assertEqual(r.status_code,status,r.content)
        return r.json()

    def test_student_grades_follow_selected_school(self):
        for key in ('A','B'):
            result=self.get('STUDENT',key,'/api/assessments/student/my-grades/')
            self.assertEqual({r['grade_record_id'] for r in result['grades']},{self.data[key]['record'].pk})

    def test_parent_cannot_use_other_school_link_even_if_same_user(self):
        for key,other in (('A','B'),('B','A')):
            self.get('PARENT',key,f"/api/communications/parent/children/{self.data[other]['link'].pk}/grades/",404)
            result=self.get('PARENT',key,f"/api/communications/parent/children/{self.data[key]['link'].pk}/grades/")
            self.assertEqual(len(result['grades']),1)

    def test_teacher_cannot_access_foreign_roster(self):
        self.get('TEACHER','A',f"/api/academics/teacher/classes/{self.data['B']['offering'].pk}/students/",403)

    def test_notification_inbox_school_scope(self):
        for key in ('A','B'):
            result=self.get('STUDENT',key,'/api/communications/notifications/')
            self.assertEqual({r['id'] for r in result['notifications']},{self.data[key]['receipt'].pk})

    def test_duplicate_enrollment_database_constraint(self):
        d=self.data['A']
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentEnrollment.objects.create(section_enrollment=d['placement'],subject_offering=d['offering'])

    def test_duplicate_submission_database_constraint(self):
        d=self.data['A']
        with self.assertRaises(IntegrityError), transaction.atomic():
            ActivitySubmission.objects.create(activity=d['activity'],enrollment=d['enrollment'],answer='duplicate')

    def test_grade_without_source_database_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            GradeRecord.objects.create(enrollment=self.data['A']['enrollment'],score=1,max_score=20)

    def test_grade_score_range_database_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            GradeRecord.objects.filter(pk=self.data['A']['record'].pk).update(score=21)

    def test_grade_cross_school_validation(self):
        a,b=self.data['A'],self.data['B']
        record=a['record']
        record.enrollment=b['enrollment']
        with self.assertRaises(ValidationError):
            record.clean()

    def test_grade_cross_school_corrupt_row_hidden(self):
        a,b=self.data['A'],self.data['B']
        GradeRecord.objects.filter(pk=a['record'].pk).update(enrollment=b['enrollment'])
        for key in ('A','B'):
            result=self.get('STUDENT',key,'/api/assessments/student/my-grades/')
            self.assertNotIn(a['record'].pk,{r['grade_record_id'] for r in result['grades']})

    def test_duplicate_notification_receipt_constraint(self):
        d=self.data['A']
        with self.assertRaises(IntegrityError), transaction.atomic():
            Notification.objects.create(event=d['event'],recipient=d['members']['STUDENT'],recipient_role='STUDENT')

    def test_notification_read_state_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Notification.objects.filter(pk=self.data['A']['receipt'].pk).update(is_read=True,read_at=None)

    def test_notification_source_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            NotificationEvent.objects.create(school=self.data['A']['school'],event_type='ACTIVITY',title='Invalid',message='',idempotency_key='s55-invalid')

    def test_grade_source_protected_from_deletion(self):
        with self.assertRaises(ProtectedError), transaction.atomic():
            self.data['A']['submission'].delete()
