import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.documents.models import Document
from apps.quizzes.models import AttemptAnswer, Choice, Question, Quiz, QuizAttempt

pytestmark = pytest.mark.django_db


@pytest.fixture
def quiz(verified_user, locker):
    return Quiz.objects.create(owner=verified_user, subject=locker, title="Suites")


@pytest.fixture
def question(quiz):
    return Question.objects.create(quiz=quiz, position=1, statement="1/n tend vers ?")


def test_a_quiz_must_belong_to_a_locker(verified_user):
    with pytest.raises(IntegrityError), transaction.atomic():
        Quiz.objects.create(owner=verified_user, subject=None, title="Sans casier")


def test_the_database_refuses_an_empty_title(verified_user, locker):
    with pytest.raises(IntegrityError), transaction.atomic():
        Quiz.objects.create(owner=verified_user, subject=locker, title="")


def test_deleting_a_locker_deletes_its_quizzes(quiz, locker):
    locker.delete()

    assert not Quiz.objects.filter(pk=quiz.pk).exists()


def test_a_question_accepts_several_wrong_answers_and_one_right(question):
    Choice.objects.create(question=question, position=1, label="0", is_correct=True)
    Choice.objects.create(question=question, position=2, label="1")
    Choice.objects.create(question=question, position=3, label="+∞")

    assert question.choices.filter(is_correct=True).count() == 1


def test_the_database_refuses_a_second_right_answer(question):
    Choice.objects.create(question=question, position=1, label="0", is_correct=True)

    with pytest.raises(IntegrityError), transaction.atomic():
        Choice.objects.create(question=question, position=2, label="1", is_correct=True)


def test_two_questions_can_each_have_their_right_answer(quiz, question):
    other = Question.objects.create(quiz=quiz, position=2, statement="2 + 2 ?")

    Choice.objects.create(question=question, position=1, label="0", is_correct=True)
    Choice.objects.create(question=other, position=1, label="4", is_correct=True)

    assert Choice.objects.filter(is_correct=True).count() == 2


def test_only_one_attempt_in_progress_per_student_and_quiz(quiz, verified_user):
    QuizAttempt.objects.create(quiz=quiz, user=verified_user)

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizAttempt.objects.create(quiz=quiz, user=verified_user)


def test_finished_attempts_do_not_block_a_new_one(quiz, verified_user):
    QuizAttempt.objects.create(
        quiz=quiz, user=verified_user, finished_at=timezone.now()
    )
    QuizAttempt.objects.create(
        quiz=quiz, user=verified_user, finished_at=timezone.now()
    )
    QuizAttempt.objects.create(quiz=quiz, user=verified_user)

    assert QuizAttempt.objects.filter(quiz=quiz, user=verified_user).count() == 3


def test_an_unanswered_question_is_stored_without_a_choice(
    quiz, question, verified_user
):
    attempt = QuizAttempt.objects.create(quiz=quiz, user=verified_user)

    answer = AttemptAnswer.objects.create(attempt=attempt, question=question)

    assert answer.selected_choice is None
    assert answer.is_correct is False


def test_deleting_the_source_course_keeps_the_question(question, verified_user, locker):
    course = Document.objects.create(
        owner=verified_user,
        subject=locker,
        title="Suites",
        kind="course",
        file="courses/suites.pdf",
        original_filename="suites.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
    )
    question.source_document = course
    question.source_page = 3
    question.save()

    course.delete()
    question.refresh_from_db()

    assert question.source_document is None
