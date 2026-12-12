from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect
from schools.models import (
    SchoolMembership,
    SchoolRoleAssignment,
)

from .models import TeacherAssignment

from accounts.views import (
    read_json,
    get_school_admin_membership,
)

from .models import (
    GradeLevelSpace,
    Section,
    Subject,
    SubjectOffering,
)


# ==========================================
# AUTHORIZATION
# ==========================================

def authorize_school_admin(request):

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

    membership = get_school_admin_membership(request)

    if membership is None:
        return None, JsonResponse(
            {"error": "School Admin access denied."},
            status=403,
        )

    return membership.school, None


def valid_text(value, max_length):

    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value.strip()) <= max_length
    )


def valid_id(value):

    return (
        type(value) is int
        and 0 < value <= 9223372036854775807
    )


def duplicate_error():

    return JsonResponse(
        {"error": "Unable to create record due to a database constraint."},
        status=409,
    )


# ==========================================
# GRADE LEVEL MANAGEMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def grade_levels(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    if request.method == "GET":

        records = GradeLevelSpace.objects.filter(
            school=school,
        ).order_by("name")

        return JsonResponse({
            "grade_levels": list(
                records.values(
                    "id",
                    "name",
                    "is_active",
                )
            )
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    name = data.get("name")

    if not valid_text(name, 100):
        return JsonResponse(
            {"error": "Valid grade level name is required."},
            status=400,
        )

    try:
        with transaction.atomic():

            grade = GradeLevelSpace.objects.create(
                school=school,
                name=name.strip(),
            )

    except IntegrityError:
        return duplicate_error()

    return JsonResponse({
        "message": "Grade level created successfully.",
        "grade_level": {
            "id": grade.pk,
            "name": grade.name,
        },
    }, status=201)


# ==========================================
# SECTION MANAGEMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def sections(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    if request.method == "GET":

        records = Section.objects.filter(
            grade_level__school=school,
        ).select_related("grade_level").order_by(
            "grade_level__name",
            "name",
        )

        return JsonResponse({
            "sections": [
                {
                    "id": section.pk,
                    "name": section.name,
                    "grade_level_id": section.grade_level_id,
                    "grade_level": section.grade_level.name,
                    "is_active": section.is_active,
                }
                for section in records
            ]
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    name = data.get("name")
    grade_level_id = data.get("grade_level_id")

    if not valid_text(name, 100) or not valid_id(grade_level_id):
        return JsonResponse(
            {"error": "Valid name and grade level ID are required."},
            status=400,
        )

    grade = GradeLevelSpace.objects.filter(
        pk=grade_level_id,
        school=school,
        is_active=True,
    ).first()

    if grade is None:
        return JsonResponse(
            {"error": "Grade level not found."},
            status=404,
        )

    try:
        with transaction.atomic():

            section = Section.objects.create(
                grade_level=grade,
                name=name.strip(),
            )

    except IntegrityError:
        return duplicate_error()

    return JsonResponse({
        "message": "Section created successfully.",
        "section": {
            "id": section.pk,
            "name": section.name,
            "grade_level_id": grade.pk,
        },
    }, status=201)


# ==========================================
# SUBJECT MANAGEMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def subjects(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    if request.method == "GET":

        records = Subject.objects.filter(
            school=school,
        ).order_by("name")

        return JsonResponse({
            "subjects": list(
                records.values(
                    "id",
                    "name",
                    "code",
                    "is_active",
                )
            )
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    name = data.get("name")
    code = data.get("code")

    if not valid_text(name, 150) or not valid_text(code, 50):
        return JsonResponse(
            {"error": "Valid subject name and code are required."},
            status=400,
        )

    try:
        with transaction.atomic():

            subject = Subject.objects.create(
                school=school,
                name=name.strip(),
                code=code.strip().upper(),
            )

    except IntegrityError:
        return duplicate_error()

    return JsonResponse({
        "message": "Subject created successfully.",
        "subject": {
            "id": subject.pk,
            "name": subject.name,
            "code": subject.code,
        },
    }, status=201)


# ==========================================
# SUBJECT OFFERING MANAGEMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def subject_offerings(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    if request.method == "GET":

        records = SubjectOffering.objects.filter(
            section__grade_level__school=school,
            subject__school=school,
        ).select_related(
            "section",
            "subject",
            "section__grade_level",
        ).order_by("pk")

        return JsonResponse({
            "subject_offerings": [
                {
                    "id": offering.pk,
                    "section_id": offering.section_id,
                    "section": offering.section.name,
                    "grade_level": (
                        offering.section.grade_level.name
                    ),
                    "subject_id": offering.subject_id,
                    "subject": offering.subject.name,
                    "subject_code": offering.subject.code,
                    "is_active": offering.is_active,
                }
                for offering in records
            ]
        })

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    section_id = data.get("section_id")
    subject_id = data.get("subject_id")

    if not valid_id(section_id) or not valid_id(subject_id):
        return JsonResponse(
            {"error": "Valid section and subject IDs are required."},
            status=400,
        )

    section = Section.objects.filter(
        pk=section_id,
        grade_level__school=school,
        grade_level__is_active=True,
        is_active=True,
    ).first()

    subject = Subject.objects.filter(
        pk=subject_id,
        school=school,
        is_active=True,
    ).first()

    if section is None or subject is None:
        return JsonResponse(
            {"error": "Section or subject not found."},
            status=404,
        )

    try:
        with transaction.atomic():

            offering = SubjectOffering.objects.create(
                section=section,
                subject=subject,
            )

    except IntegrityError:
        return duplicate_error()

    return JsonResponse({
        "message": "Subject offering created successfully.",
        "subject_offering": {
            "id": offering.pk,
            "section_id": section.pk,
            "subject_id": subject.pk,
            "subject": subject.name,
        },
    }, status=201)

   # ==========================================
# TEACHER ASSIGNMENT MANAGEMENT
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def teacher_assignments(request):

    school, error = authorize_school_admin(request)

    if error is not None:
        return error

    # Retrieve teacher assignments
    if request.method == "GET":

        assignments = TeacherAssignment.objects.filter(
            membership__school=school,
            subject_offering__section__grade_level__school=school,
            subject_offering__subject__school=school,
        ).select_related(
            "membership__user",
            "subject_offering__subject",
            "subject_offering__section__grade_level",
        ).order_by("pk")

        return JsonResponse({
            "teacher_assignments": [
                {
                    "id": assignment.pk,
                    "membership_id": assignment.membership_id,
                    "teacher_id": assignment.membership.user_id,
                    "teacher_name": (
                        assignment.membership.user.get_full_name()
                    ),
                    "email": assignment.membership.user.email,
                    "subject_offering_id": (
                        assignment.subject_offering_id
                    ),
                    "subject": (
                        assignment.subject_offering.subject.name
                    ),
                    "section": (
                        assignment.subject_offering.section.name
                    ),
                    "grade_level": (
                        assignment.subject_offering.section.grade_level.name
                    ),
                    "is_active": assignment.is_active,
                }
                for assignment in assignments
            ]
        })

    # Create teacher assignment
    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Invalid JSON request."},
            status=400,
        )

    membership_id = data.get("membership_id")
    offering_id = data.get("subject_offering_id")

    if not valid_id(membership_id) or not valid_id(offering_id):
        return JsonResponse(
            {"error": "Valid membership and offering IDs are required."},
            status=400,
        )

    # Validate teacher membership
    teacher = SchoolMembership.objects.filter(
        pk=membership_id,
        school=school,
        status=SchoolMembership.Status.ACTIVE,
        user__is_active=True,
        role_assignments__role=SchoolRoleAssignment.Role.TEACHER,
        role_assignments__is_active=True,
    ).first()

    if teacher is None:
        return JsonResponse(
            {"error": "Active teacher membership not found."},
            status=404,
        )

    # Validate subject offering
    offering = SubjectOffering.objects.filter(
        pk=offering_id,
        section__grade_level__school=school,
        subject__school=school,
        section__grade_level__is_active=True,
        section__is_active=True,
        subject__is_active=True,
        is_active=True,
    ).first()

    if offering is None:
        return JsonResponse(
            {"error": "Active subject offering not found."},
            status=404,
        )

    try:
        with transaction.atomic():

            assignment, created = (
                TeacherAssignment.objects.get_or_create(
                    membership=teacher,
                    subject_offering=offering,
                )
            )

    except IntegrityError:
        return duplicate_error()

    if not created:
        return JsonResponse(
            {"error": "Teacher assignment already exists."},
            status=409,
        )

    return JsonResponse({
        "message": "Teacher assigned successfully.",
        "teacher_assignment": {
            "id": assignment.pk,
            "membership_id": teacher.pk,
            "teacher_name": teacher.user.get_full_name(),
            "subject_offering_id": offering.pk,
            "subject": offering.subject.name,
            "section": offering.section.name,
            "is_active": assignment.is_active,
        },
    }, status=201)

    # ==========================================
# TEACHER - MY CLASSES
# ==========================================

@require_http_methods(["GET"])
def teacher_my_classes(request):

    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    if not request.user.is_active:
        return JsonResponse(
            {"error": "Inactive account."},
            status=403,
        )

    school_id = request.session.get("active_school_id")

    if not school_id:
        return JsonResponse(
            {"error": "Select a school first."},
            status=403,
        )

    membership = SchoolMembership.objects.filter(
        user=request.user,
        school_id=school_id,
        school__is_active=True,
        status=SchoolMembership.Status.ACTIVE,
        role_assignments__role=SchoolRoleAssignment.Role.TEACHER,
        role_assignments__is_active=True,
    ).first()

    if membership is None:
        return JsonResponse(
            {"error": "Teacher access denied."},
            status=403,
        )

    assignments = TeacherAssignment.objects.filter(
        membership=membership,
        is_active=True,
        subject_offering__is_active=True,
        subject_offering__subject__school_id=school_id,
        subject_offering__subject__is_active=True,
        subject_offering__section__is_active=True,
        subject_offering__section__grade_level__school_id=school_id,
        subject_offering__section__grade_level__is_active=True,
    ).select_related(
        "subject_offering__subject",
        "subject_offering__section__grade_level",
    ).order_by("pk")

    return JsonResponse({
        "teacher": {
            "id": request.user.pk,
            "name": request.user.get_full_name(),
        },
        "classes": [
            {
                "assignment_id": assignment.pk,
                "subject_offering_id": (
                    assignment.subject_offering_id
                ),
                "subject": (
                    assignment.subject_offering.subject.name
                ),
                "subject_code": (
                    assignment.subject_offering.subject.code
                ),
                "section": (
                    assignment.subject_offering.section.name
                ),
                "grade_level": (
                    assignment.subject_offering.section.grade_level.name
                ),
            }
            for assignment in assignments
        ],
    })
from django.views.decorators.http import require_GET


@require_GET
def teacher_management_history(request):
    from .enrollment_views import get_role_membership
    from .models import SchoolManagementHistory
    membership, error = get_role_membership(request, "TEACHER")
    if error is not None:
        return error
    entries = SchoolManagementHistory.objects.filter(school_id=membership.school_id, actor=membership)
    return JsonResponse({"records": list(entries.values("id","created_at","resource_type","resource_id","action","reason"))})
