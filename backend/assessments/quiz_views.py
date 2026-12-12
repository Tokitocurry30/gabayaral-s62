from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from django.views.decorators.http import (
    require_GET,
    require_POST,
    require_http_methods,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from communications.notification_service import notify_quiz

from schools.models import SchoolRoleAssignment

from academics.views import valid_id
from academics.enrollment_views import get_role_membership

from communications.announcement_service import (
    teacher_offerings,
)

from .models import (
    Quiz,
    QuizVersion,
    QuizQuestion,
    QuizQuestionOption,
)

from .quiz_service import (
    teacher_quizzes,
    student_quiz_versions,
    serialize_quiz,
)


def bad_request(message):

    return JsonResponse(
        {"error": message},
        status=400,
    )


def valid_text(value, max_length):

    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value.strip()) <= max_length
    )


def valid_number(value, minimum, maximum):

    return (
        type(value) is int
        and minimum <= value <= maximum
    )


def parse_quiz_datetime(value):

    if not isinstance(value, str):
        return None

    try:
        result = parse_datetime(value)
    except ValueError:
        return None

    if result is None:
        return None

    if timezone.is_naive(result):
        return None

    return result


# ==========================================
# TEACHER QUIZ LIST AND CREATION
# ==========================================

@require_http_methods(["GET", "POST"])
@csrf_protect
def teacher_quiz_list(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if request.method == "GET":

        quizzes = teacher_quizzes(membership)

        records = []

        for quiz in quizzes:

            version = quiz.versions.order_by(
                "-version_number"
            ).first()

            if version:
                records.append(
                    serialize_quiz(version)
                )

        return JsonResponse({
            "total_quizzes": len(records),
            "quizzes": records,
        })

    return save_quiz_draft(request, membership)


def save_quiz_draft(request, membership, quiz_id=None):
    data = read_json(request)

    if not isinstance(data, dict):
        return bad_request("Invalid JSON request.")

    title = data.get("title")
    instructions = data.get("instructions", "")
    offering_id = data.get("subject_offering_id")

    duration = data.get("duration_minutes")
    max_attempts = data.get("max_attempts", 1)

    available_from = parse_quiz_datetime(
        data.get("available_from")
    )

    available_until = parse_quiz_datetime(
        data.get("available_until")
    )

    questions = data.get("questions")

    if not valid_text(title, 255):
        return bad_request("Invalid quiz title.")

    if (
        not isinstance(instructions, str)
        or len(instructions) > 20000
    ):
        return bad_request("Invalid instructions.")

    if not valid_id(offering_id):
        return bad_request("Invalid subject offering.")

    if not teacher_offerings(membership).filter(
        subject_offering_id=offering_id
    ).exists():

        return JsonResponse(
            {"error": "Subject offering not found."},
            status=404,
        )

    if not valid_number(duration, 1, 1440):
        return bad_request("Invalid quiz duration.")

    if not valid_number(max_attempts, 1, 100):
        return bad_request("Invalid attempt limit.")

    if (
        available_from is None
        or available_until is None
        or available_until <= available_from
        or available_until <= timezone.now()
    ):
        return bad_request("Invalid availability dates.")

    if (
        not isinstance(questions, list)
        or not 1 <= len(questions) <= 100
    ):
        return bad_request(
            "Provide between 1 and 100 questions."
        )

    # Validate all questions before saving anything.

    validated_questions = []

    for index, question in enumerate(questions, start=1):

        if not isinstance(question, dict):
            return bad_request(
                f"Invalid question {index}."
            )

        text = question.get("question_text")
        question_type = question.get("question_type")
        points = question.get("points", 1)
        options = question.get("options", [])

        if not valid_text(text, 10000):
            return bad_request(
                f"Invalid question text at question {index}."
            )

        if question_type not in QuizQuestion.QuestionType.values:
            return bad_request(
                f"Invalid question type at question {index}."
            )

        if not valid_number(points, 1, 1000):
            return bad_request(
                f"Invalid points at question {index}."
            )

        if not isinstance(options, list):
            return bad_request("Invalid options.")

        if question_type == "SHORT_ANSWER":

            if options:
                return bad_request(
                    "Short-answer questions cannot have options."
                )

        else:

            if not 2 <= len(options) <= 10:
                return bad_request(
                    f"Question {index} requires 2 to 10 options."
                )

            correct_count = 0
            option_texts = []

            for option in options:

                if not isinstance(option, dict):
                    return bad_request("Invalid option.")

                if not valid_text(option.get("text"), 1000):
                    return bad_request("Invalid option text.")

                if type(option.get("is_correct")) is not bool:
                    return bad_request(
                        "is_correct must be true or false."
                    )

                if option["is_correct"]:
                    correct_count += 1

                option_texts.append(
                    option["text"].strip().casefold()
                )

            if len(set(option_texts)) != len(option_texts):
                return bad_request(
                    "Duplicate options are not allowed."
                )

            if question_type == "TRUE_FALSE":

                if (
                    len(options) != 2
                    or set(option_texts) != {"true", "false"}
                ):
                    return bad_request(
                        "True/False requires True and False options."
                    )

            if question_type in (
                "MULTIPLE_CHOICE",
                "TRUE_FALSE",
            ):

                if correct_count != 1:
                    return bad_request(
                        "Exactly one correct option is required."
                    )

            if question_type == "MULTIPLE_SELECT":

                if correct_count < 1:
                    return bad_request(
                        "At least one correct option is required."
                    )

        validated_questions.append({
            "text": text.strip(),
            "type": question_type,
            "points": points,
            "options": options,
        })

    # Save quiz, version, questions and options atomically.

    with transaction.atomic():

        number = 1
        if quiz_id is None:
            quiz = Quiz.objects.create(author=membership, subject_offering_id=offering_id)
        else:
            quiz = Quiz.objects.select_for_update().filter(
                pk=quiz_id, author=membership, subject_offering_id__in=teacher_offerings(membership)).first()
            if quiz is None:
                return JsonResponse({"error": "Quiz not found."}, status=404)
            latest = quiz.versions.order_by("-version_number").first()
            if (quiz.status != Quiz.Status.DRAFT or not latest or latest.pk != data.get("version_id")
                    or quiz.subject_offering_id != offering_id):
                return JsonResponse({"error": "Draft changed. Reload before editing."}, status=409)
            number = latest.version_number + 1

        version = QuizVersion.objects.create(
            quiz=quiz,
            version_number=number,
            title=title.strip(),
            instructions=instructions.strip(),
            available_from=available_from,
            available_until=available_until,
            duration_minutes=duration,
            max_attempts=max_attempts,
        )

        for position, question in enumerate(
            validated_questions,
            start=1,
        ):

            record = QuizQuestion.objects.create(
                version=version,
                question_text=question["text"],
                question_type=question["type"],
                points=question["points"],
                position=position,
            )

            for option_position, option in enumerate(
                question["options"],
                start=1,
            ):

                QuizQuestionOption.objects.create(
                    question=record,
                    option_text=option["text"].strip(),
                    is_correct=option["is_correct"],
                    position=option_position,
                )

    return JsonResponse({
        "message": "Quiz draft created successfully.",
        "quiz": serialize_quiz(
            version,
            include_questions=True,
            include_correct_answers=True,
        ),
    }, status=201)


# ==========================================
# TEACHER QUIZ DETAILS
# ==========================================

@csrf_protect
@require_http_methods(['GET', 'PUT'])
def teacher_quiz_detail(request, quiz_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(quiz_id):
        return bad_request("Invalid quiz ID.")

    if request.method == 'PUT':
        return save_quiz_draft(request, membership, quiz_id)

    quiz = teacher_quizzes(membership).filter(
        pk=quiz_id
    ).first()

    if quiz is None:

        return JsonResponse(
            {"error": "Quiz not found."},
            status=404,
        )

    version = quiz.versions.order_by(
        "-version_number"
    ).first()

    if version is None:

        return JsonResponse(
            {"error": "Quiz version not found."},
            status=404,
        )

    return JsonResponse({
        "quiz": serialize_quiz(
            version,
            include_questions=True,
            include_correct_answers=True,
        ),
    })


# ==========================================
# PUBLISH QUIZ
# ==========================================

@require_POST
@csrf_protect
def publish_quiz(request, quiz_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(quiz_id):
        return bad_request("Invalid quiz ID.")

    with transaction.atomic():

        quiz = Quiz.objects.select_for_update().filter(
            pk=quiz_id,
            author=membership,
            subject_offering_id__in=teacher_offerings(
                membership
            ),
        ).first()

        if quiz is None:

            return JsonResponse(
                {"error": "Quiz not found."},
                status=404,
            )

        if quiz.status != Quiz.Status.DRAFT:

            return JsonResponse(
                {"error": "Quiz is not a draft."},
                status=409,
            )

        version = quiz.versions.order_by(
            "-version_number"
        ).first()

        if (
            version is None
            or not version.questions.exists()
        ):
            return bad_request(
                "Quiz must contain questions."
            )

        if version.available_until <= timezone.now():
            return bad_request(
                "Quiz availability has already ended."
            )

        version.published_at = timezone.now()

        version.save(
            update_fields=["published_at"]
        )

        quiz.status = Quiz.Status.PUBLISHED

        quiz.save(
            update_fields=["status"]
        )

        notify_quiz(version)

    return JsonResponse({
        "message": "Quiz published successfully.",
        "quiz": serialize_quiz(version),
    })


# ==========================================
# STUDENT QUIZ LIST
# ==========================================

@require_GET
def student_quiz_list(request):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    versions, enrollments = student_quiz_versions(
        membership
    )

    records = [
        serialize_quiz(version)
        for version in versions.order_by(
            "available_until",
            "pk",
        )
    ]

    return JsonResponse({
        "total_quizzes": len(records),
        "quizzes": records,
    })