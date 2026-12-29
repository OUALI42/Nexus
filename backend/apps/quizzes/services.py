from collections.abc import Sequence

from django.db import transaction

from apps.core.models import ContentSource

from .models import Choice, Question, Quiz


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
