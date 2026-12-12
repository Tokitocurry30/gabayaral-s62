from django.db.models import OuterRef, Subquery
from django.utils import timezone

from communications.announcement_service import (
    teacher_offerings,
)

from academics.enrollment_views import (
    active_student_enrollments,
)

from .models import (
    Quiz,
    QuizVersion,
)


# ==========================================
# TEACHER QUIZ ACCESS
# ==========================================

def teacher_quizzes(membership):

    return Quiz.objects.filter(
        author=membership,
        subject_offering_id__in=teacher_offerings(
            membership
        ),
    ).select_related(
        "subject_offering__subject",
        "subject_offering__section",
    )


# ==========================================
# STUDENT QUIZ ACCESS
# ==========================================

def student_quiz_versions(membership):

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        section_enrollment__membership=membership,
    )

    offering_ids = enrollments.values_list(
        "subject_offering_id",
        flat=True,
    )

    latest_published = QuizVersion.objects.filter(
        quiz_id=OuterRef("quiz_id"),
        published_at__isnull=False,
    ).order_by(
        "-version_number"
    ).values("pk")[:1]

    versions = QuizVersion.objects.filter(
        pk=Subquery(latest_published),
        quiz__status=Quiz.Status.PUBLISHED,
        quiz__author__school_id=membership.school_id,
        quiz__subject_offering_id__in=offering_ids,
        published_at__lte=timezone.now(),
    ).select_related(
        "quiz__subject_offering__subject",
        "quiz__subject_offering__section",
    )

    return versions, enrollments


# ==========================================
# QUIZ SERIALIZER
# ==========================================

def serialize_quiz(
    version,
    include_questions=False,
    include_correct_answers=False,
):

    quiz = version.quiz
    offering = quiz.subject_offering
    now = timezone.now()

    if version.published_at is None:
        availability = "DRAFT"

    elif now < version.available_from:
        availability = "UPCOMING"

    elif now >= version.available_until:
        availability = "CLOSED"

    else:
        availability = "AVAILABLE"

    questions = list(
        version.questions.prefetch_related(
            "options"
        ).all()
    )

    data = {
        "quiz_id": quiz.pk,
        "version_id": version.pk,
        "version_number": version.version_number,
        "title": version.title,
        "instructions": version.instructions,
        "subject_offering_id": offering.pk,
        "subject": offering.subject.name,
        "section": offering.section.name,
        "status": quiz.status,
        "availability": availability,
        "available_from": (
            version.available_from.isoformat()
        ),
        "available_until": (
            version.available_until.isoformat()
        ),
        "duration_minutes": version.duration_minutes,
        "max_attempts": version.max_attempts,
        "total_questions": len(questions),
        "max_score": sum(
            question.points
            for question in questions
        ),
    }

    if include_questions:

        data["questions"] = []

        for question in questions:

            options = []

            for option in question.options.all():

                option_data = {
                    "id": option.pk,
                    "text": option.option_text,
                    "position": option.position,
                }

                if include_correct_answers:
                    option_data["is_correct"] = (
                        option.is_correct
                    )

                options.append(option_data)

            data["questions"].append({
                "id": question.pk,
                "question_text": question.question_text,
                "question_type": question.question_type,
                "points": question.points,
                "position": question.position,
                "options": options,
            })

    return data