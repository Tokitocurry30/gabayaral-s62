from django.db import transaction
from django.http import JsonResponse

from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from schools.models import School, SchoolRoleAssignment

from academics.models import (
    Section,
    SubjectOffering,
    TeacherAssignment,
)

from academics.views import valid_id

from academics.enrollment_views import get_role_membership

from academics.management_service import record_management_action


def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


@require_POST
@csrf_protect
def copy_subjects(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.SCHOOL_ADMIN,
    )

    if error is not None:
        return error

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    source_id = data.get("source_section_id")

    destination_id = data.get("destination_section_id")

    offering_ids = data.get("subject_offering_ids")

    preview = data.get("preview", True)

    if not valid_id(source_id):

        return error_response("Invalid source section.")

    if not valid_id(destination_id):

        return error_response("Invalid destination section.")

    if source_id == destination_id:

        return error_response(
            "Source and destination must be different."
        )

    if type(preview) is not bool:

        return error_response("Invalid preview value.")

    if (
        not isinstance(offering_ids, list)
        or not offering_ids
        or len(offering_ids) > 100
        or not all(valid_id(pk) for pk in offering_ids)
    ):

        return error_response(
            "Select valid subject offerings."
        )

    offering_ids = list(set(offering_ids))

    with transaction.atomic():

        school = School.objects.select_for_update().filter(
            pk=membership.school_id,
            is_active=True,
        ).first()

        if school is None:

            return error_response(
                "School unavailable.",
                403,
            )

        sections = Section.objects.filter(

            grade_level__school=school,

            grade_level__is_active=True,

            is_active=True,
        )

        source = sections.filter(
            pk=source_id,
        ).first()

        destination = sections.filter(
            pk=destination_id,
        ).first()

        if source is None or destination is None:

            return error_response(
                "Section not found.",
                404,
            )

        offerings = list(

            SubjectOffering.objects.filter(

                pk__in=offering_ids,

                section=source,

                subject__school=school,

                subject__is_active=True,

                is_active=True,

            ).select_related("subject")
        )

        if len(offerings) != len(offering_ids):

            return error_response(
                "One or more offerings are invalid."
            )

        results = []

        created_count = 0

        skipped_count = 0

        for offering in offerings:

            existing = SubjectOffering.objects.filter(

                section=destination,

                subject=offering.subject,

            ).first()

            teacher_suggestions = [

                {
                    "membership_id": assignment.membership_id,

                    "name": (
                        assignment.membership.user.get_full_name()
                        or assignment.membership.user.email
                    ),
                }

                for assignment in TeacherAssignment.objects.filter(

                    subject_offering=offering,

                    membership__school=school,

                    membership__status="ACTIVE",

                    membership__user__is_active=True,

                    membership__role_assignments__role="TEACHER",

                    membership__role_assignments__is_active=True,

                    is_active=True,

                ).select_related(
                    "membership__user"
                ).distinct()
            ]

            result = {

                "source_offering_id": offering.pk,

                "subject_id": offering.subject_id,

                "subject": offering.subject.name,

                "subject_code": offering.subject.code,

                "teacher_suggestions": teacher_suggestions,

                "destination_offering_id": None,
            }

            if existing is not None:

                result["status"] = (

                    "ALREADY_EXISTS"

                    if existing.is_active

                    else "ARCHIVED_EXISTS"
                )

                result["destination_offering_id"] = existing.pk

                skipped_count += 1

            elif preview:

                result["status"] = "READY_TO_COPY"

            else:

                copied, created = (
                    SubjectOffering.objects.get_or_create(

                        section=destination,

                        subject=offering.subject,

                        defaults={"is_active": True},
                    )
                )

                result["destination_offering_id"] = copied.pk

                if created:

                    result["status"] = "CREATED"

                    created_count += 1

                    record_management_action(

                        membership,

                        "subject-offerings",

                        copied.pk,

                        "COPY",

                        {},

                        {
                            "section_id": destination.pk,

                            "subject_id": offering.subject_id,

                            "source_offering_id": offering.pk,
                        },

                        "Copied subject from another section.",
                    )

                else:

                    result["status"] = "ALREADY_EXISTS"

                    skipped_count += 1

            results.append(result)

    return JsonResponse({

        "preview": preview,

        "source_section": source.name,

        "destination_section": destination.name,

        "total_selected": len(offerings),

        "ready_to_copy": sum(
            item["status"] == "READY_TO_COPY"
            for item in results
        ),

        "created_count": created_count,

        "skipped_count": skipped_count,

        "results": results,
    })