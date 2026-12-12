from django.db.models import OuterRef, Subquery
from django.utils import timezone

from academics.models import TeacherAssignment

from academics.enrollment_views import (
    active_student_enrollments,
)

from .models import AnnouncementVersion


def teacher_offerings(membership):

    school_id = membership.school_id

    return TeacherAssignment.objects.filter(
        membership=membership,
        is_active=True,

        subject_offering__is_active=True,

        subject_offering__subject__school_id=school_id,
        subject_offering__subject__is_active=True,

        subject_offering__section__is_active=True,

        subject_offering__section__grade_level__school_id=school_id,
        subject_offering__section__grade_level__is_active=True,

    ).values_list(
        "subject_offering_id",
        flat=True,
    )


def latest_versions():

    now = timezone.now()
    latest = AnnouncementVersion.objects.filter(
        announcement_id=OuterRef("announcement_id"),
        published_at__lte=now,
    ).order_by("-version_number", "-pk").values("pk")[:1]
    return AnnouncementVersion.objects.filter(pk=Subquery(latest))


def student_announcements(membership):

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        section_enrollment__membership=membership,
    )

    offering_ids = enrollments.values_list(
        "subject_offering_id",
        flat=True,
    )

    versions = latest_versions().filter(
        announcement__author__school_id=membership.school_id,
        targets__subject_offering_id__in=offering_ids,
    ).select_related(
        "announcement__author__user",
    ).distinct().order_by("-published_at", "-pk")

    return versions, enrollments


def serialize_announcement(version):

    author = version.announcement.author.user

    return {
        "announcement_id": version.announcement_id,
        "version_id": version.pk,
        "version_number": version.version_number,
        "title": version.title,
        "content": version.content,
        "author": author.get_full_name() or author.email,
        "requires_parent_acknowledgment": (
            version.requires_parent_acknowledgment
        ),
        "published_at": version.published_at.isoformat(),
    }