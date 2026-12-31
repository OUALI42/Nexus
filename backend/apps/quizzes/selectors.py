from django.db.models import Count, Exists, OuterRef, Prefetch, Subquery
from django.shortcuts import get_object_or_404

from .models import Question, Quiz, QuizAttempt


def quizzes_in(locker):
    """The quizzes of a locker, with what the list needs, in a single query."""
    open_attempts = QuizAttempt.objects.filter(
        quiz=OuterRef("pk"), user=OuterRef("owner"), finished_at__isnull=True
    )
    last_finished = QuizAttempt.objects.filter(
        quiz=OuterRef("pk"), user=OuterRef("owner"), finished_at__isnull=False
    ).order_by("-finished_at")
    return locker.quizzes.annotate(
        question_count=Count("questions", distinct=True),
        in_progress=Exists(open_attempts),
        last_attempt_id=Subquery(last_finished.values("pk")[:1]),
        last_score=Subquery(last_finished.values("score")[:1]),
        last_max_score=Subquery(last_finished.values("max_score")[:1]),
    ).order_by("-created_at")


def get_quiz(user, pk) -> Quiz:
    """404 for someone else's quiz, exactly like a missing one (ADR-009)."""
    questions = Question.objects.prefetch_related("choices")
    return get_object_or_404(
        Quiz.objects.prefetch_related(Prefetch("questions", queryset=questions)),
        pk=pk,
        owner=user,
        subject__owner=user,
    )


def get_attempt(user, pk) -> QuizAttempt:
    return get_object_or_404(
        QuizAttempt.objects.select_related("quiz"),
        pk=pk,
        user=user,
        quiz__owner=user,
    )
