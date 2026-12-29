from collections.abc import Sequence
from decimal import Decimal

from django.db import transaction
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError

from apps.core.models import ContentSource

from .models import AttemptAnswer, Choice, Question, Quiz, QuizAttempt


class InvalidQuiz(ValueError):
    """A quiz that breaks a rule the database cannot check on its own."""


def _check_choices(choices: Sequence[tuple[str, bool]]) -> None:
    # MySQL guarantees "at most one right answer" (uniq_correct_choice_per_question).
    # "At least one" spans several rows: it is checked here, before writing.
    if len(choices) < 2:
        raise InvalidQuiz("a question needs at least 2 choices")
    if sum(1 for _, correct in choices if correct) != 1:
        raise InvalidQuiz("a question needs exactly one right answer")


@transaction.atomic
def create_generated_quiz(*, owner, locker_id, title, questions, documents, ai_job):
    """`questions`: items with statement, choices [(label, is_correct)],
    explanation, source_document_id and source_page. All or nothing."""
    for item in questions:
        _check_choices(item.choices)

    quiz = Quiz.objects.create(
        owner=owner,
        subject_id=locker_id,
        title=title,
        source=ContentSource.AI,
        ai_job=ai_job,
    )
    quiz.documents.add(*documents)

    for position, item in enumerate(questions, start=1):
        question = Question.objects.create(
            quiz=quiz,
            position=position,
            statement=item.statement,
            explanation=item.explanation,
            source_document_id=item.source_document_id,
            source_page=item.source_page,
        )
        Choice.objects.bulk_create(
            Choice(question=question, position=index, label=label, is_correct=correct)
            for index, (label, correct) in enumerate(item.choices, start=1)
        )
    return quiz


class AttemptFinished(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "attempt_finished"
    default_detail = "Ce QCM est déjà terminé : tu ne peux plus modifier tes réponses."


def start_or_resume_attempt(user, quiz) -> tuple[QuizAttempt, bool]:
    """Returns (attempt, created). A double click is safe: the unique constraint
    on open attempts makes get_or_create read the row created by the other request."""
    return QuizAttempt.objects.get_or_create(
        quiz=quiz,
        user=user,
        finished_at=None,
        defaults={"max_score": quiz.questions.count()},
    )


@transaction.atomic
def save_answer(attempt, *, question_id: int, choice_id: int) -> None:
    attempt = QuizAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.finished_at is not None:
        raise AttemptFinished()

    question = attempt.quiz.questions.filter(pk=question_id).first()
    if question is None:
        raise Http404
    # The choice must belong to this question: the database cannot check it.
    choice = question.choices.filter(pk=choice_id).first()
    if choice is None:
        raise ValidationError(
            {"choice_id": ["Cette proposition n'appartient pas à la question."]}
        )

    AttemptAnswer.objects.update_or_create(
        attempt=attempt, question=question, defaults={"selected_choice": choice}
    )


@transaction.atomic
def submit_attempt(attempt) -> QuizAttempt:
    """Scores and freezes the attempt. Submitting twice returns the same result."""
    attempt = QuizAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.finished_at is not None:
        return attempt

    answers = {
        answer.question_id: answer
        for answer in attempt.answers.select_related("selected_choice")
    }
    questions = list(attempt.quiz.questions.all())
    score = Decimal(0)
    for question in questions:
        # A question left without an answer is recorded too, as wrong.
        answer = answers.get(question.pk) or AttemptAnswer(
            attempt=attempt, question=question
        )
        answer.is_correct = (
            answer.selected_choice is not None and answer.selected_choice.is_correct
        )
        answer.points = Decimal(1) if answer.is_correct else Decimal(0)
        answer.save()
        score += answer.points

    attempt.score = score
    attempt.max_score = len(questions)
    attempt.finished_at = timezone.now()
    attempt.save(update_fields=["score", "max_score", "finished_at"])
    return attempt
