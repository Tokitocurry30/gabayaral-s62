from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import (
    SchoolMembership,
    SchoolRoleAssignment,
)

from .models import (
    Section,
    SubjectOffering,
    TeacherAssignment,
    StudentSectionEnrollment,
    StudentEnrollment,
)

from .views import (
    authorize_school_admin,
    valid_id,
    duplicate_error,
)


# ==========================================
# ROLE AUTHORIZATION
# ==========================================

def get_role_membership(request, role):

    if not request.user.is_authenticated:
        return None, JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    if not request.user.is_active:
        return None, JsonResponse(
            {"error": "Inactive account."},
            status=403,
        )

    school_id = request.session.get("active_school_id")

    membership = SchoolMembership.objects.filter(
        user=request.user,
        school_id=school_id,
        school__is_active=True,
        status=SchoolMembership.Status.ACTIVE,
        role_assignments__role=role,
        role_assignments__is_active=True,
    ).first()

    if membership is None:
        return None, JsonResponse(
            {"error": "Access denied."},
            status=403,
        )

    return membership, None


# ==========================================
# ACTIVE STUDENT ENROLLMENTS
# ==========================================

def active_student_enrollments(school_id):

    return StudentEnrollment.objects.filter(
        is_active=True,

        section_enrollment__is_active=True,

        section_enrollment__membership__school_id=school_id,

        section_enrollment__membership__status=(
            SchoolMembership.Status.ACTIVE
        ),

        section_enrollment__membership__user__is_active=True,

        section_enrollment__membership__role_assignments__role=(
            SchoolRoleAssignment.Role.STUDENT
        ),

        section_enrollment__membership__role_assignments__is_active=True,

        section_enrollment__section__grade_level__school_id=school_id,

        subject_offering__section_id=F(
            "section_enrollment__section_id"
        ),

        subject_offering__section__grade_level__school_id=school_id,

        subject_offering__subject__school_id=school_id,

        subject_offering__is_active=True,

        subject_offering__subject__is_active=True,

        subject_offering__section__is_active=True,

        subject_offering__section__grade_level__is_active=True,

    ).distinct()


# ==========================================
# SCHOOL ADMIN - SECTION ENROLLMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def section_enrollments(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    if request.method == "GET":

        records = StudentSectionEnrollment.objects.filter(
            membership__school=school,
            section__grade_level__school=school,
        ).select_related(
            "membership__user",
            "section__grade_level",
        ).order_by("pk")

        return JsonResponse({
            "section_enrollments": [
                {
                    "id": record.pk,
                    "membership_id": record.membership_id,
                    "student_id": record.membership.user_id,
                    "student_name": (
                        record.membership.user.get_full_name()
                    ),
                    "section_id": record.section_id,
                    "section": record.section.name,
                    "grade_level": record.section.grade_level.name,
                    "is_active": record.is_active,
                }
                for record in records
            ]
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    membership_id = data.get("membership_id")
    section_id = data.get("section_id")

    if not valid_id(membership_id) or not valid_id(section_id):
        return JsonResponse(
            {"error": "Valid membership and section IDs are required."},
            status=400,
        )

    student = SchoolMembership.objects.filter(
        pk=membership_id,
        school=school,
        status=SchoolMembership.Status.ACTIVE,
        user__is_active=True,
        role_assignments__role=SchoolRoleAssignment.Role.STUDENT,
        role_assignments__is_active=True,
    ).first()

    if student is None:
        return JsonResponse(
            {"error": "Active student membership not found."},
            status=404,
        )

    section = Section.objects.filter(
        pk=section_id,
        grade_level__school=school,
        grade_level__is_active=True,
        is_active=True,
    ).first()

    if section is None:
        return JsonResponse(
            {"error": "Active section not found."},
            status=404,
        )

    try:
        with transaction.atomic():

            enrollment, created = (
                StudentSectionEnrollment.objects.get_or_create(
                    membership=student,
                    section=section,
                )
            )

    except IntegrityError:
        return duplicate_error()

    if not created:
        return JsonResponse(
            {"error": "Section enrollment already exists."},
            status=409,
        )

    return JsonResponse({
        "message": "Student enrolled in section successfully.",
        "section_enrollment": {
            "id": enrollment.pk,
            "membership_id": student.pk,
            "student_name": student.user.get_full_name(),
            "section_id": section.pk,
            "section": section.name,
        },
    }, status=201)


# ==========================================
# SCHOOL ADMIN - SUBJECT ENROLLMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def subject_enrollments(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    if request.method == "GET":

        records = StudentEnrollment.objects.filter(
            section_enrollment__membership__school=school,
            section_enrollment__section__grade_level__school=school,
            subject_offering__section__grade_level__school=school,
            subject_offering__subject__school=school,
            subject_offering__section_id=F(
                "section_enrollment__section_id"
            ),
        ).select_related(
            "section_enrollment__membership__user",
            "subject_offering__subject",
            "subject_offering__section",
        ).order_by("pk")

        return JsonResponse({
            "subject_enrollments": [
                {
                    "id": record.pk,
                    "section_enrollment_id": (
                        record.section_enrollment_id
                    ),
                    "student_name": (
                        record.section_enrollment
                        .membership.user.get_full_name()
                    ),
                    "subject_offering_id": (
                        record.subject_offering_id
                    ),
                    "subject": record.subject_offering.subject.name,
                    "section": record.subject_offering.section.name,
                    "is_active": record.is_active,
                }
                for record in records
            ]
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    enrollment_id = data.get("section_enrollment_id")
    offering_id = data.get("subject_offering_id")

    if not valid_id(enrollment_id) or not valid_id(offering_id):
        return JsonResponse(
            {"error": "Valid enrollment and offering IDs are required."},
            status=400,
        )

    section_enrollment = StudentSectionEnrollment.objects.filter(
        pk=enrollment_id,
        membership__school=school,
        membership__status=SchoolMembership.Status.ACTIVE,
        membership__user__is_active=True,
        membership__role_assignments__role=(
            SchoolRoleAssignment.Role.STUDENT
        ),
        membership__role_assignments__is_active=True,
        section__grade_level__school=school,
        section__grade_level__is_active=True,
        section__is_active=True,
        is_active=True,
    ).first()

    if section_enrollment is None:
        return JsonResponse(
            {"error": "Active section enrollment not found."},
            status=404,
        )

    offering = SubjectOffering.objects.filter(
        pk=offering_id,
        section_id=section_enrollment.section_id,
        section__grade_level__school=school,
        section__grade_level__is_active=True,
        section__is_active=True,
        subject__school=school,
        subject__is_active=True,
        is_active=True,
    ).first()

    if offering is None:
        return JsonResponse(
            {
                "error": (
                    "Active subject offering not found "
                    "in the student's section."
                )
            },
            status=404,
        )

    try:
        with transaction.atomic():

            enrollment, created = (
                StudentEnrollment.objects.get_or_create(
                    section_enrollment=section_enrollment,
                    subject_offering=offering,
                )
            )

    except IntegrityError:
        return duplicate_error()

    if not created:
        return JsonResponse(
            {"error": "Subject enrollment already exists."},
            status=409,
        )

    return JsonResponse({
        "message": "Student enrolled in subject successfully.",
        "student_enrollment": {
            "id": enrollment.pk,
            "section_enrollment_id": section_enrollment.pk,
            "subject_offering_id": offering.pk,
            "subject": offering.subject.name,
        },
    }, status=201)


# ==========================================
# TEACHER - CLASS ROSTER
# ==========================================

@require_http_methods(["GET"])
def teacher_class_roster(request, offering_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(offering_id):
        return JsonResponse(
            {"error": "Invalid offering ID."},
            status=400,
        )

    assignment = TeacherAssignment.objects.filter(
        membership=membership,
        subject_offering_id=offering_id,
        subject_offering__section__grade_level__school_id=(
            membership.school_id
        ),
        subject_offering__subject__school_id=membership.school_id,
        subject_offering__section__grade_level__is_active=True,
        subject_offering__section__is_active=True,
        subject_offering__subject__is_active=True,
        subject_offering__is_active=True,
        is_active=True,
    ).select_related(
        "subject_offering__subject",
        "subject_offering__section",
    ).first()

    if assignment is None:
        return JsonResponse(
            {"error": "You are not assigned to this class."},
            status=403,
        )

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        subject_offering_id=offering_id,
    ).select_related(
        "section_enrollment__membership__user",
    ).order_by(
        "section_enrollment__membership__user__last_name",
        "pk",
    )

    students = [
        {
            "enrollment_id": enrollment.pk,
            "student_id": (
                enrollment.section_enrollment.membership.user_id
            ),
            "student_name": (
                enrollment.section_enrollment
                .membership.user.get_full_name()
            ),
            "email": (
                enrollment.section_enrollment.membership.user.email
            ),
        }
        for enrollment in enrollments
    ]

    return JsonResponse({
        "subject_offering_id": offering_id,
        "subject": assignment.subject_offering.subject.name,
        "section": assignment.subject_offering.section.name,
        "total_students": len(students),
        "students": students,
    })



# ==========================================
# STUDENT - MY SUBJECTS
# ==========================================

@require_http_methods(["GET"])
def student_my_subjects(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    enrollments = list(
        active_student_enrollments(
            membership.school_id
        ).filter(
            section_enrollment__membership=membership,
        ).select_related(
            "subject_offering__subject",
            "subject_offering__section__grade_level",
        ).order_by("pk")
    )

    offering_ids = [
        enrollment.subject_offering_id
        for enrollment in enrollments
    ]

    # Retrieve authorized teachers in one query.

    teacher_assignments = (
        TeacherAssignment.objects.filter(
            subject_offering_id__in=offering_ids,
            membership__school_id=membership.school_id,
            membership__school__is_active=True,
            membership__status=SchoolMembership.Status.ACTIVE,
            membership__user__is_active=True,
            membership__role_assignments__role=(
                SchoolRoleAssignment.Role.TEACHER
            ),
            membership__role_assignments__is_active=True,
            subject_offering__is_active=True,
            subject_offering__subject__is_active=True,
            subject_offering__subject__school_id=(
                membership.school_id
            ),
            subject_offering__section__is_active=True,
            subject_offering__section__grade_level__is_active=True,
            subject_offering__section__grade_level__school_id=(
                membership.school_id
            ),
            is_active=True,
        ).select_related(
            "membership__user",
        ).distinct().order_by("pk")
    )

    teachers_by_offering = {}

    for assignment in teacher_assignments:

        teacher = assignment.membership.user

        teachers_by_offering.setdefault(
            assignment.subject_offering_id,
            [],
        ).append({
            "id": teacher.pk,
            "membership_id": assignment.membership_id,
            "assignment_id": assignment.pk,
            "name": teacher.get_full_name(),
        })

    subjects = []

    for enrollment in enrollments:

        offering = enrollment.subject_offering
        subject = offering.subject
        section = offering.section
        grade_level = section.grade_level

        teachers = teachers_by_offering.get(
            offering.pk,
            [],
        )

        # Do not silently select a teacher when
        # conflicting active assignments exist.

        teacher = (
            teachers[0]
            if len(teachers) == 1
            else None
        )

        if len(teachers) == 1:
            teacher_status = "ASSIGNED"

        elif len(teachers) == 0:
            teacher_status = "UNASSIGNED"

        else:
            teacher_status = "ASSIGNMENT_CONFLICT"

        subjects.append({

            "enrollment_id": enrollment.pk,

            "section_enrollment_id": (
                enrollment.section_enrollment_id
            ),

            "subject_offering_id": offering.pk,

            "subject_id": subject.pk,
            "subject": subject.name,
            "subject_code": subject.code,

            "section_id": section.pk,
            "section": section.name,

            "grade_level_id": grade_level.pk,
            "grade_level": grade_level.name,

            "teacher": teacher,

            "teacher_name": (
                teacher["name"]
                if teacher
                else None
            ),

            "teacher_status": teacher_status,

            "is_active": enrollment.is_active,

            "enrolled_at": (
                enrollment.created_at.isoformat()
            ),
        })

    return JsonResponse({

        "student": {
            "id": request.user.pk,
            "name": request.user.get_full_name(),
            "membership_id": membership.pk,
        },

        "school_id": membership.school_id,

        "total_subjects": len(subjects),

        "subjects": subjects,

    })
