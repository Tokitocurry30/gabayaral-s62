from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
from accounts.views import read_json
from academics.enrollment_views import get_role_membership
from academics.management_service import record_management_action, resource_snapshot
from academics.models import Subject, Section, SubjectOffering, TeacherAssignment
from schools.models import School, SchoolMembership


def invalid(message, status=400):
    return JsonResponse({"error": message}, status=status)


def admin_school(request):
    member, denied = get_role_membership(request, "SCHOOL_ADMIN")
    if denied is not None:
        return None, None, denied
    school = School.objects.select_for_update().filter(pk=member.school_id, is_active=True).first()
    if school is None:
        return None, None, invalid("School unavailable.", 403)
    return member, school, None


def identifier(value):
    return type(value) is int and 0 < value <= 9223372036854775807


@never_cache
@csrf_protect
@require_http_methods(["GET", "PATCH"])
@transaction.atomic
def profile(request):
    member, school, denied = admin_school(request)
    if denied is not None:
        return denied
    if request.method == "PATCH":
        data = read_json(request)
        if not isinstance(data, dict) or set(data) != {"name"}:
            return invalid("Provide the school name.")
        name = data["name"]
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 255:
            return invalid("Enter a school name of up to 255 characters.")
        before = school.name
        school.name = name.strip()
        if before != school.name:
            school.save(update_fields=["name"])
            record_management_action(member, "school-profile", school.pk, "EDIT",
                                     {"name": before}, {"name": school.name}, "School profile update")
    return JsonResponse({"name": school.name, "code": school.code, "is_active": school.is_active})


@never_cache
@csrf_protect
@require_POST
@transaction.atomic
def change_assignment(request, kind):
    member, school, denied = admin_school(request)
    if denied is not None:
        return denied
    data = read_json(request)
    keys = {"id", "reason", "membership_id"} if kind == "teacher" else {"id", "reason", "section_id", "subject_id"}
    if not isinstance(data, dict) or set(data) != keys or not all(identifier(data[k]) for k in keys - {"reason"}):
        return invalid("Select valid records and provide a reason.")
    reason = data["reason"]
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 2000:
        return invalid("Provide a reason of up to 2000 characters.")
    offerings = SubjectOffering.objects.filter(subject__school=school, section__grade_level__school=school,
                                               subject__is_active=True, section__is_active=True,
                                               section__grade_level__is_active=True, is_active=True)
    if kind == "teacher":
        old = TeacherAssignment.objects.select_for_update(of=("self",)).filter(
            pk=data["id"], membership__school=school, subject_offering__in=offerings, is_active=True).first()
        teacher = SchoolMembership.objects.filter(pk=data["membership_id"], school=school, status="ACTIVE",
            user__is_active=True, role_assignments__role="TEACHER", role_assignments__is_active=True).first()
        if not old or not teacher:
            return invalid("Teacher or assignment unavailable.",404)
        if old.membership_id == teacher.pk:
            return invalid("Select a different teacher.")
        new, created = TeacherAssignment.objects.select_for_update().get_or_create(
            membership=teacher, subject_offering_id=old.subject_offering_id)
        if not created and new.is_active:
            return invalid("Teacher already assigned.",409)
        previous = resource_snapshot(old)
        old.is_active = False
        old.save(update_fields=["is_active"])
        if not new.is_active:
            new.is_active = True
            new.save(update_fields=["is_active"])
        record_management_action(member, "teacher-assignments", old.pk, "REPLACE", previous, resource_snapshot(new), reason.strip())
    else:
        offering = offerings.select_for_update(of=("self",)).filter(pk=data["id"]).first()
        subject = Subject.objects.filter(pk=data["subject_id"], school=school, is_active=True).first()
        section = Section.objects.filter(pk=data["section_id"], grade_level__school=school,
                                         grade_level__is_active=True, is_active=True).first()
        if not offering or not subject or not section:
            return invalid("Offering, subject or section unavailable.",404)
        # All dependent records, including archived records, retain their original academic context.
        for relation in offering._meta.related_objects:
            if relation.related_model.objects.filter(**{relation.field.name: offering}).exists():
                return invalid("This offering already has linked records. Create a separate offering.",409)
        previous = resource_snapshot(offering)
        offering.subject, offering.section = subject, section
        try:
            with transaction.atomic():
                offering.save(update_fields=["subject","section"])
        except IntegrityError:
            return invalid("That offering already exists.",409)
        record_management_action(member, "subject-offerings", offering.pk, "EDIT", previous, resource_snapshot(offering), reason.strip())
    return JsonResponse({"updated": True})
