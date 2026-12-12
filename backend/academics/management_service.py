from .models import (
    GradeLevelSpace,
    Section,
    Subject,
    SubjectOffering,
    TeacherAssignment,
    StudentSectionEnrollment,
    StudentEnrollment,
    SchoolManagementHistory,
)


RESOURCE_MODELS = {

    "grade-levels": GradeLevelSpace,

    "sections": Section,

    "subjects": Subject,

    "subject-offerings": SubjectOffering,

    "teacher-assignments": TeacherAssignment,

    "section-enrollments": StudentSectionEnrollment,

    "subject-enrollments": StudentEnrollment,
}


# ==========================================
# SCHOOL-SCOPED RESOURCE QUERYSETS
# ==========================================

def school_resources(resource_type, school_id):

    model = RESOURCE_MODELS[resource_type]

    if resource_type in ("grade-levels", "subjects"):

        return model.objects.filter(
            school_id=school_id,
        )

    if resource_type == "sections":

        return model.objects.filter(
            grade_level__school_id=school_id,
        )

    if resource_type == "subject-offerings":

        return model.objects.filter(
            subject__school_id=school_id,
            section__grade_level__school_id=school_id,
        )

    if resource_type == "teacher-assignments":

        return model.objects.filter(
            membership__school_id=school_id,
            subject_offering__subject__school_id=school_id,
            subject_offering__section__grade_level__school_id=school_id,
        )

    if resource_type == "section-enrollments":

        return model.objects.filter(
            membership__school_id=school_id,
            section__grade_level__school_id=school_id,
        )

    return model.objects.filter(
        section_enrollment__membership__school_id=school_id,
        section_enrollment__section__grade_level__school_id=school_id,
        subject_offering__subject__school_id=school_id,
        subject_offering__section__grade_level__school_id=school_id,
    )


# ==========================================
# SERIALIZE MANAGEMENT RECORD
# ==========================================

def resource_snapshot(record):

    data = {
        "id": record.pk,
        "is_active": record.is_active,
    }

    for field in (
        "name",
        "code",
        "grade_level_id",
        "section_id",
        "subject_id",
        "membership_id",
        "subject_offering_id",
        "section_enrollment_id",
    ):

        if hasattr(record, field):

            data[field] = getattr(record, field)

    return data


# ==========================================
# VALIDATE ARCHIVING
# ==========================================

def archive_blocker(resource_type, record):

    if resource_type == "grade-levels":

        if Section.objects.filter(
            grade_level=record,
            is_active=True,
        ).exists():

            return "Archive active sections first."

    elif resource_type == "sections":

        if SubjectOffering.objects.filter(
            section=record,
            is_active=True,
        ).exists():

            return "Archive active subject offerings first."

        if StudentSectionEnrollment.objects.filter(
            section=record,
            is_active=True,
        ).exists():

            return "Active student placements must be resolved first."

    elif resource_type == "subjects":

        if SubjectOffering.objects.filter(
            subject=record,
            is_active=True,
        ).exists():

            return "Archive active subject offerings first."

    elif resource_type == "subject-offerings":

        if TeacherAssignment.objects.filter(
            subject_offering=record,
            is_active=True,
        ).exists():

            return "Resolve active teacher assignments first."

        if StudentEnrollment.objects.filter(
            subject_offering=record,
            is_active=True,
        ).exists():

            return "Resolve active student enrollments first."

    elif resource_type == "section-enrollments":

        if StudentEnrollment.objects.filter(
            section_enrollment=record,
            is_active=True,
        ).exists():

            return "Resolve active subject enrollments first."

    return None


# ==========================================
# VALIDATE RESTORATION
# ==========================================

def restore_blocker(resource_type, record):

    if resource_type == "sections":

        if not record.grade_level.is_active:

            return "Restore the grade level first."

    elif resource_type == "subject-offerings":

        if not record.subject.is_active:

            return "Restore the subject first."

        if not record.section.is_active:

            return "Restore the section first."

        if not record.section.grade_level.is_active:

            return "Restore the grade level first."

    elif resource_type in ("section-enrollments", "subject-enrollments"):
        placement = record if resource_type == "section-enrollments" else record.section_enrollment
        student = placement.membership
        section = placement.section
        if (student.status != "ACTIVE" or not student.user.is_active
                or not student.role_assignments.filter(role="STUDENT", is_active=True).exists()
                or student.school_id != section.grade_level.school_id
                or not section.is_active or not section.grade_level.is_active):
            return "The student and section must be active in this school."
        if resource_type == "subject-enrollments":
            offering = record.subject_offering
            if (not placement.is_active or not offering.is_active or not offering.subject.is_active
                    or offering.section_id != section.pk or offering.subject.school_id != student.school_id):
                return "Restore the placement and an eligible offering first."

    elif resource_type == "teacher-assignments":
        teacher, offering = record.membership, record.subject_offering
        if (teacher.status != "ACTIVE" or not teacher.user.is_active
                or not teacher.role_assignments.filter(role="TEACHER", is_active=True).exists()
                or not offering.is_active or not offering.subject.is_active
                or not offering.section.is_active or not offering.section.grade_level.is_active
                or offering.subject.school_id != teacher.school_id
                or offering.section.grade_level.school_id != teacher.school_id):
            return "Restore an authorized teacher and active offering first."

    return None


# ==========================================
# RECORD MANAGEMENT HISTORY
# ==========================================

def record_management_action(
    membership,
    resource_type,
    resource_id,
    action,
    previous_data,
    new_data,
    reason,
):

    return SchoolManagementHistory.objects.create(

        school_id=membership.school_id,

        actor=membership,

        resource_type=resource_type,

        resource_id=resource_id,

        action=action,

        previous_data=previous_data,

        new_data=new_data,

        reason=reason,
    )