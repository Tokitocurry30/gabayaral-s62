from .grade_service import sync_quiz_grade
from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from django.views.decorators.http import (
    require_GET,
    require_POST,
)

from django.views.decorators.csrf import csrf_protect

from accounts.views import read_json

from communications.notification_service import notify_quiz_release

from schools.models import SchoolRoleAssignment

from academics.models import StudentEnrollment

from academics.views import valid_id

from academics.enrollment_views import (
    get_role_membership,
    active_student_enrollments,
)

from .models import (
    QuizAttempt,
    QuizQuestion,
    QuizAnswer,
    QuizAnswerOption,
)

from .quiz_service import (
    teacher_quizzes,
    student_quiz_versions,
)

from .quiz_attempt_service import (
    serialize_attempt,
    score_question,
    recalculate_attempt_score,
    finalize_expired_attempt,
)


# ==========================================
# RESPONSE HELPERS
# ==========================================

def error_response(message, status=400):

    return JsonResponse(
        {"error": message},
        status=status,
    )


# ==========================================
# AUTHORIZED STUDENT ATTEMPTS
# ==========================================

def student_attempts(membership):

    enrollments = active_student_enrollments(
        membership.school_id
    ).filter(
        section_enrollment__membership=membership,
    )

    from django.db.models import F

    return QuizAttempt.objects.filter(
        enrollment__in=enrollments,
        version__quiz__author__school_id=membership.school_id,
        enrollment__subject_offering_id=F(
            "version__quiz__subject_offering_id"
        ),
    )


# ==========================================
# AUTHORIZED TEACHER ATTEMPTS
# ==========================================

def teacher_attempts(membership):

    from django.db.models import F

    return QuizAttempt.objects.filter(
        version__quiz__in=teacher_quizzes(membership),
        enrollment__in=active_student_enrollments(membership.school_id),
        enrollment__section_enrollment__membership__school_id=(
            membership.school_id
        ),
        enrollment__subject_offering_id=F(
            "version__quiz__subject_offering_id"
        ),
    )


# ==========================================
# START OR RESUME QUIZ
# ==========================================

@require_POST
@csrf_protect
def start_quiz(request, version_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not valid_id(version_id):
        return error_response("Invalid quiz version ID.")

    versions, enrollments = student_quiz_versions(
        membership
    )

    version = versions.filter(
        pk=version_id
    ).first()

    if version is None:
        return error_response(
            "Quiz not found.",
            404,
        )

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    enrollment_id = data.get("enrollment_id")

    if not valid_id(enrollment_id):
        return error_response("Invalid enrollment ID.")

    enrollment = enrollments.filter(
        pk=enrollment_id,
        subject_offering_id=(
            version.quiz.subject_offering_id
        ),
    ).first()

    if enrollment is None:
        return error_response(
            "Authorized enrollment not found.",
            404,
        )

    with transaction.atomic():

        # Lock enrollment to prevent concurrent requests
        # from bypassing the configured attempt limit.

        StudentEnrollment.objects.select_for_update().get(
            pk=enrollment.pk
        )

        # Recheck eligibility after obtaining the lock.

        current_versions, current_enrollments = (
            student_quiz_versions(membership)
        )

        version = current_versions.filter(
            pk=version_id
        ).first()

        if version is None:
            return error_response("Quiz not found.", 404)

        if not current_enrollments.filter(
            pk=enrollment.pk,
            subject_offering_id=(
                version.quiz.subject_offering_id
            ),
        ).exists():

            return error_response(
                "Authorized enrollment not found.",
                404,
            )

        now = timezone.now()

        attempts = QuizAttempt.objects.filter(
            version=version,
            enrollment=enrollment,
        )

        # Expired attempts still count toward the limit.

        for expired_id in attempts.filter(status=QuizAttempt.Status.IN_PROGRESS, expires_at__lte=now).values_list("pk", flat=True):
            finalize_expired_attempt(expired_id)

        if not (
            version.available_from <= now
            < version.available_until
        ):

            return error_response(
                "Quiz is not currently available.",
                409,
            )

        existing_attempt = attempts.filter(
            status=QuizAttempt.Status.IN_PROGRESS,
            expires_at__gt=now,
        ).first()

        if existing_attempt:

            return JsonResponse({
                "message": "Quiz attempt resumed.",
                "attempt": serialize_attempt(
                    existing_attempt,
                    include_questions=True,
                ),
            })

        used_attempts = attempts.count()

        if used_attempts >= version.max_attempts:

            return error_response(
                "Maximum quiz attempts reached.",
                409,
            )

        max_score = sum(
            question.points
            for question in version.questions.all()
        )

        expires_at = min(
            now + timedelta(
                minutes=version.duration_minutes
            ),
            version.available_until,
        )

        attempt = QuizAttempt.objects.create(
            version=version,
            enrollment=enrollment,
            attempt_number=used_attempts + 1,
            status=QuizAttempt.Status.IN_PROGRESS,
            started_at=now,
            expires_at=expires_at,
            max_score=max_score,
        )

    return JsonResponse({
        "message": "Quiz attempt started.",
        "attempt": serialize_attempt(
            attempt,
            include_questions=True,
        ),
    }, status=201)


# ==========================================
# GET STUDENT QUIZ ATTEMPT
# ==========================================

@require_GET
def student_attempt_detail(request, attempt_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not valid_id(attempt_id):
        return error_response("Invalid attempt ID.")

    attempt = student_attempts(
        membership
    ).filter(
        pk=attempt_id
    ).first()

    if attempt is None:
        return error_response(
            "Quiz attempt not found.",
            404,
        )

    response = JsonResponse({
        "attempt": serialize_attempt(
            attempt,
            include_questions=True,
        ),
    })
    response["Cache-Control"] = "private, no-store"
    return response



# ==========================================
# SUBMIT QUIZ ANSWERS
# ==========================================

@require_POST
@csrf_protect
def submit_quiz(request, attempt_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not valid_id(attempt_id):
        return error_response("Invalid attempt ID.")

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    answers = data.get("answers")

    if not isinstance(answers, list):
        return error_response("Invalid answers.")

    if len(answers) > 100:
        return error_response("Too many answers.")

    with transaction.atomic():

        attempt = student_attempts(
            membership
        ).select_for_update(
            of=("self",)
        ).filter(
            pk=attempt_id
        ).first()

        if attempt is None:

            return error_response(
                "Quiz attempt not found.",
                404,
            )

        if attempt.status != QuizAttempt.Status.IN_PROGRESS:

            return error_response(
                "Quiz attempt is no longer active.",
                409,
            )

        if timezone.now() >= attempt.expires_at:

            attempt = finalize_expired_attempt(attempt.pk)
            return JsonResponse({"error": "Quiz time expired; saved answers finalized.", "attempt": serialize_attempt(attempt)}, status=409)

        questions = {
            question.pk: question
            for question in (
                attempt.version.questions
                .prefetch_related("options")
                .all()
            )
        }

        validated_answers = {}

        # Validate every answer before writing records.

        for item in answers:

            if not isinstance(item, dict):
                return error_response("Invalid answer.")

            question_id = item.get("question_id")

            if (
                not valid_id(question_id)
                or question_id not in questions
            ):

                return error_response(
                    "Invalid question ID."
                )

            if question_id in validated_answers:

                return error_response(
                    "Duplicate question answer."
                )

            question = questions[question_id]

            option_ids = item.get(
                "selected_option_ids",
                [],
            )

            answer_value = item.get(
                "answer_value",
                "",
            )

            if not isinstance(option_ids, list):
                return error_response("Invalid options.")

            if any(
                not valid_id(option_id)
                for option_id in option_ids
            ):

                return error_response(
                    "Invalid option ID."
                )

            if len(set(option_ids)) != len(option_ids):

                return error_response(
                    "Duplicate selected option."
                )

            if (
                not isinstance(answer_value, str)
                or len(answer_value) > 20000
            ):

                return error_response(
                    "Invalid text answer."
                )

            if (
                question.question_type
                == QuizQuestion.QuestionType.SHORT_ANSWER
            ):

                if option_ids:

                    return error_response(
                        "Short answers cannot contain options."
                    )

            else:

                if answer_value.strip():

                    return error_response(
                        "This question requires selected options."
                    )

                allowed_ids = {
                    option.pk
                    for option in question.options.all()
                }

                if not set(option_ids).issubset(
                    allowed_ids
                ):

                    return error_response(
                        "Option does not belong to the question."
                    )

                if question.question_type in (
                    QuizQuestion.QuestionType.MULTIPLE_CHOICE,
                    QuizQuestion.QuestionType.TRUE_FALSE,
                ):

                    if len(option_ids) > 1:

                        return error_response(
                            "Only one option may be selected."
                        )

            validated_answers[question_id] = {
                "option_ids": option_ids,
                "answer_value": answer_value.strip(),
            }

        # Check the deadline again after validation.

        if timezone.now() >= attempt.expires_at:

            attempt = finalize_expired_attempt(attempt.pk)
            return JsonResponse({"error": "Quiz time expired; saved answers finalized.", "attempt": serialize_attempt(attempt)}, status=409)

        # Explicit final answers override saved drafts; omitted answers retain drafts.
        for draft in attempt.answers.prefetch_related("selected_options"):
            if draft.question_id in questions:
                validated_answers.setdefault(draft.question_id, {
                    "option_ids": [x.option_id for x in draft.selected_options.all()],
                    "answer_value": draft.answer_value,
                })

        # Save answers, including unanswered questions.

        for question_id, question in questions.items():

            item = validated_answers.get(
                question_id,
                {
                    "option_ids": [],
                    "answer_value": "",
                },
            )

            points = score_question(
                question,
                item["option_ids"],
            )

            if (
                question.question_type
                == QuizQuestion.QuestionType.SHORT_ANSWER
                and not item["answer_value"]
            ):

                points = 0

            answer, _ = QuizAnswer.objects.update_or_create(
                attempt=attempt,
                question=question,
                defaults={"answer_value": item["answer_value"],
                          "awarded_points": points, "saved_at": timezone.now()},
            )
            answer.selected_options.all().delete()

            QuizAnswerOption.objects.bulk_create([
                QuizAnswerOption(
                    answer=answer,
                    option_id=option_id,
                )
                for option_id in item["option_ids"]
            ])

        attempt.status = QuizAttempt.Status.SUBMITTED

        attempt.submitted_at = timezone.now()

        attempt.save(
            update_fields=[
                "status",
                "submitted_at",
            ]
        )

        recalculate_attempt_score(attempt)

    return JsonResponse({
        "message": "Quiz submitted successfully.",
        "attempt": serialize_attempt(attempt),
    })


# ==========================================
# STUDENT QUIZ HISTORY
# ==========================================

@require_GET
def student_quiz_history(request):
    membership, error = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if error is not None:
        return error

    status = request.GET.get("status", "ALL").upper()
    if status not in {"ALL", "IN_PROGRESS", "SUBMITTED", "EXPIRED"}:
        return error_response("Invalid attempt status.")
    attempts = student_attempts(membership).select_related(
        "version__quiz__subject_offering__subject",
        "version__quiz__subject_offering__section__grade_level",
    ).order_by("-started_at", "-pk")
    for param, field in (("subject_offering_id", "enrollment__subject_offering_id"), ("quiz_id", "version__quiz_id")):
        raw = request.GET.get(param)
        if raw is not None:
            try:
                value = int(raw)
            except (ValueError, TypeError):
                return error_response("Invalid " + param + ".")
            if not valid_id(value):
                return error_response("Invalid " + param + ".")
            attempts = attempts.filter(**{field: value})
    records = []
    for attempt in attempts:
        item = serialize_attempt(attempt)
        if status == "ALL" or item["status"] == status:
            records.append(item)
    response = JsonResponse({"total_attempts": len(records), "attempts": records})
    response["Cache-Control"] = "private, no-store"
    return response


# ==========================================
# TEACHER QUIZ RESULTS
# ==========================================

@require_GET
def teacher_quiz_results(request, quiz_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(quiz_id):
        return error_response("Invalid quiz ID.")

    quiz = teacher_quizzes(
        membership
    ).filter(
        pk=quiz_id
    ).first()

    if quiz is None:

        return error_response(
            "Quiz not found.",
            404,
        )

    attempts = teacher_attempts(
        membership
    ).filter(
        version__quiz=quiz,
    ).select_related(
        "version__quiz",
        "enrollment__section_enrollment__membership__user",
    ).order_by(
        "-started_at",
        "-pk",
    )

    results = []

    for attempt in attempts:

        student = (
            attempt.enrollment
            .section_enrollment
            .membership
            .user
        )

        record = serialize_attempt(
            attempt,
            teacher_view=True,
        )

        record["student_name"] = (
            student.get_full_name()
            or student.email
        )

        results.append(record)

    return JsonResponse({
        "quiz_id": quiz.pk,
        "total_attempts": len(results),
        "results": results,
    })


# ==========================================
# TEACHER ATTEMPT DETAILS
# ==========================================

@require_GET
def teacher_attempt_detail(request, attempt_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(attempt_id):
        return error_response("Invalid attempt ID.")

    attempt = teacher_attempts(
        membership
    ).filter(
        pk=attempt_id
    ).first()

    if attempt is None:

        return error_response(
            "Quiz attempt not found.",
            404,
        )

    if attempt.status != QuizAttempt.Status.SUBMITTED:

        return error_response(
            "Quiz has not been submitted.",
            409,
        )

    answers = []

    records = attempt.answers.filter(question__version_id=attempt.version_id).select_related(
        "question",
    ).prefetch_related(
        "selected_options__option",
    )

    for answer in records:

        answers.append({
            "answer_id": answer.pk,
            "question_id": answer.question_id,
            "question_text": (
                answer.question.question_text
            ),
            "question_type": (
                answer.question.question_type
            ),
            "answer_value": answer.answer_value,
            "awarded_points": answer.awarded_points,
            "max_points": answer.question.points,

            "selected_options": [
                {
                    "id": selected.option_id,
                    "text": selected.option.option_text,
                }
                for selected in answer.selected_options.all()
            ],
        })

    return JsonResponse({
        "attempt": serialize_attempt(
            attempt,
            teacher_view=True,
        ),
        "answers": answers,
    })


# ==========================================
# MANUAL SHORT-ANSWER GRADING
# ==========================================

@require_POST
@csrf_protect
def grade_quiz_answer(request, answer_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(answer_id):
        return error_response("Invalid answer ID.")

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    points = data.get("awarded_points")

    if type(points) is not int or points < 0:

        return error_response(
            "Invalid awarded points."
        )

    with transaction.atomic():

        answer = QuizAnswer.objects.filter(
            pk=answer_id,
            attempt__in=teacher_attempts(membership),
            question__version_id=models_version_reference(),
        ).first()

        if answer is None:

            return error_response(
                "Quiz answer not found.",
                404,
            )

        attempt = teacher_attempts(
            membership
        ).select_for_update(
            of=("self",)
        ).filter(
            pk=answer.attempt_id
        ).first()

        if attempt is None:
            return error_response("Attempt not found.", 404)

        answer = QuizAnswer.objects.select_related(
            "question"
        ).get(pk=answer_id)

        if attempt.status != QuizAttempt.Status.SUBMITTED:

            return error_response(
                "Quiz has not been submitted.",
                409,
            )

        if attempt.grade_released_at is not None:

            return error_response(
                "Released grades require the grade correction workflow.",
                409,
            )

        if (
            answer.question.question_type
            != QuizQuestion.QuestionType.SHORT_ANSWER
        ):

            return error_response(
                "Only short answers require manual grading."
            )

        if points > answer.question.points:

            return error_response(
                "Points exceed the question maximum."
            )

        if answer.awarded_points is not None:

            return error_response(
                "Answer has already been graded.",
                409,
            )

        answer.awarded_points = points

        answer.save(
            update_fields=["awarded_points"]
        )

        recalculate_attempt_score(attempt)

    return JsonResponse({
        "message": "Answer graded successfully.",
        "answer_id": answer.pk,
        "awarded_points": answer.awarded_points,
        "attempt": serialize_attempt(
            attempt,
            teacher_view=True,
        ),
    })


def models_version_reference():

    from django.db.models import F

    return F("attempt__version_id")


# ==========================================
# RELEASE QUIZ GRADE AND FEEDBACK
# ==========================================

@require_POST
@csrf_protect
def release_quiz_grade(request, attempt_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.TEACHER,
    )

    if error is not None:
        return error

    if not valid_id(attempt_id):
        return error_response("Invalid attempt ID.")

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    release_grade = data.get("release_grade", False)

    release_feedback = data.get(
        "release_feedback",
        False,
    )

    feedback = data.get("feedback")

    if (
        type(release_grade) is not bool
        or type(release_feedback) is not bool
    ):

        return error_response(
            "Invalid release settings."
        )

    if feedback is not None and (
        not isinstance(feedback, str)
        or len(feedback) > 10000
    ):

        return error_response("Invalid feedback.")

    with transaction.atomic():

        attempt = teacher_attempts(
            membership
        ).select_for_update(
            of=("self",)
        ).filter(
            pk=attempt_id
        ).first()

        if attempt is None:

            return error_response(
                "Quiz attempt not found.",
                404,
            )

        if attempt.status != QuizAttempt.Status.SUBMITTED:

            return error_response(
                "Quiz has not been submitted.",
                409,
            )

        if release_grade and attempt.score is None:

            return error_response(
                "Complete all manual grading first.",
                409,
            )

        if feedback is not None:

            if attempt.feedback_released_at is not None:

                return error_response(
                    "Released feedback requires a correction workflow.",
                    409,
                )

            attempt.feedback = feedback.strip()

        now = timezone.now()
        new_grade_release = release_grade and attempt.grade_released_at is None
        new_feedback_release = release_feedback and attempt.feedback_released_at is None

        if (
            release_grade
            and attempt.grade_released_at is None
        ):

            attempt.grade_released_at = now

        if (
            release_feedback
            and attempt.feedback_released_at is None
        ):

            attempt.feedback_released_at = now

        attempt.save(
            update_fields=[
                "grade_released_at",
                "feedback",
                "feedback_released_at",
            ]
        )

        sync_quiz_grade(attempt, membership)
        notify_quiz_release(
            attempt,
            grade=new_grade_release,
            feedback=new_feedback_release,
        )

    return JsonResponse({
        "message": "Quiz release settings updated.",
        "attempt": serialize_attempt(
            attempt,
            teacher_view=True,
        ),
    })

@require_POST
@csrf_protect
def save_quiz_answers(request, attempt_id):

    membership, error = get_role_membership(
        request,
        SchoolRoleAssignment.Role.STUDENT,
    )

    if error is not None:
        return error

    if not valid_id(attempt_id):
        return error_response("Invalid attempt ID.")

    data = read_json(request)

    if not isinstance(data, dict):
        return error_response("Invalid JSON request.")

    answers = data.get("answers")

    if not isinstance(answers, list):
        return error_response("Invalid answers.")

    if len(answers) > 100:
        return error_response("Too many answers.")

    with transaction.atomic():

        attempt = student_attempts(
            membership
        ).select_for_update(
            of=("self",)
        ).filter(
            pk=attempt_id
        ).first()

        if attempt is None:

            return error_response(
                "Quiz attempt not found.",
                404,
            )

        if attempt.status != QuizAttempt.Status.IN_PROGRESS:

            return error_response(
                "Quiz attempt is no longer active.",
                409,
            )

        if timezone.now() >= attempt.expires_at:

            attempt = finalize_expired_attempt(attempt.pk)
            return JsonResponse({"error": "Quiz time expired; saved answers finalized.", "attempt": serialize_attempt(attempt)}, status=409)

        questions = {
            question.pk: question
            for question in (
                attempt.version.questions
                .prefetch_related("options")
                .all()
            )
        }

        validated_answers = {}

        # Validate every answer before writing records.

        for item in answers:

            if not isinstance(item, dict):
                return error_response("Invalid answer.")

            question_id = item.get("question_id")

            if (
                not valid_id(question_id)
                or question_id not in questions
            ):

                return error_response(
                    "Invalid question ID."
                )

            if question_id in validated_answers:

                return error_response(
                    "Duplicate question answer."
                )

            question = questions[question_id]

            option_ids = item.get(
                "selected_option_ids",
                [],
            )

            answer_value = item.get(
                "answer_value",
                "",
            )

            if not isinstance(option_ids, list):
                return error_response("Invalid options.")

            if any(
                not valid_id(option_id)
                for option_id in option_ids
            ):

                return error_response(
                    "Invalid option ID."
                )

            if len(set(option_ids)) != len(option_ids):

                return error_response(
                    "Duplicate selected option."
                )

            if (
                not isinstance(answer_value, str)
                or len(answer_value) > 20000
            ):

                return error_response(
                    "Invalid text answer."
                )

            if (
                question.question_type
                == QuizQuestion.QuestionType.SHORT_ANSWER
            ):

                if option_ids:

                    return error_response(
                        "Short answers cannot contain options."
                    )

            else:

                if answer_value.strip():

                    return error_response(
                        "This question requires selected options."
                    )

                allowed_ids = {
                    option.pk
                    for option in question.options.all()
                }

                if not set(option_ids).issubset(
                    allowed_ids
                ):

                    return error_response(
                        "Option does not belong to the question."
                    )

                if question.question_type in (
                    QuizQuestion.QuestionType.MULTIPLE_CHOICE,
                    QuizQuestion.QuestionType.TRUE_FALSE,
                ):

                    if len(option_ids) > 1:

                        return error_response(
                            "Only one option may be selected."
                        )

            validated_answers[question_id] = {
                "option_ids": option_ids,
                "answer_value": answer_value.strip(),
            }

        # Check the deadline again after validation.

        if timezone.now() >= attempt.expires_at:

            attempt = finalize_expired_attempt(attempt.pk)
            return JsonResponse({"error": "Quiz time expired; saved answers finalized.", "attempt": serialize_attempt(attempt)}, status=409)

        for question_id, item in validated_answers.items():
            answer, _ = QuizAnswer.objects.update_or_create(
                attempt=attempt, question_id=question_id,
                defaults={"answer_value": item["answer_value"],
                          "awarded_points": None, "saved_at": timezone.now()},
            )
            answer.selected_options.all().delete()
            QuizAnswerOption.objects.bulk_create([
                QuizAnswerOption(answer=answer, option_id=option_id)
                for option_id in item["option_ids"]
            ])
        return JsonResponse({"message": "Answers saved.",
                             "attempt": serialize_attempt(attempt, include_questions=True)})


@require_GET
def recover_quiz_attempts(request):
    membership, error = get_role_membership(
        request, SchoolRoleAssignment.Role.STUDENT,
    )
    if error is not None:
        return error

    now = timezone.now()
    attempts = student_attempts(membership).filter(
        status=QuizAttempt.Status.IN_PROGRESS,
        expires_at__gt=now,
    ).select_related("version__quiz").order_by("expires_at", "pk")
    records = [serialize_attempt(attempt) for attempt in attempts]
    response = JsonResponse({
        "server_time": now.isoformat(),
        "attempts": [record for record in records if record["can_resume"]],
    })
    response["Cache-Control"] = "private, no-store"
    return response
