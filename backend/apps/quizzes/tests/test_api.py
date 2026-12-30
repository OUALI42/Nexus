import pytest
from django.urls import reverse
from django.utils import timezone

from apps.ai.quiz_generation import GeneratedQuestion
from apps.core.testing import CSRF_SECRET
from apps.documents.tests.helpers import make_ready_course
from apps.quizzes.models import Quiz, QuizAttempt
from apps.quizzes.serializers import AttemptResultSerializer
from apps.quizzes.services import create_generated_quiz
from apps.subjects.models import Subject

pytestmark = pytest.mark.django_db

# Anything that would reveal the right answer before the end.
SECRETS = ["is_correct", "correct_choice_id", "explanation", "Explication"]


def test_the_percentage_is_rounded_half_up_like_the_front(quiz, verified_user):
    attempt = QuizAttempt.objects.create(
        quiz=quiz, user=verified_user, score=5, max_score=8, finished_at=timezone.now()
    )

    assert AttemptResultSerializer(attempt).data["percentage"] == 63


@pytest.fixture
def course(verified_user, locker):
    return make_ready_course(verified_user, locker)


def build_quiz(owner, locker, course, count=3):
    questions = [
        GeneratedQuestion(
            statement=f"Question {n} ?",
            choices=[
                ("Juste", True),
                ("Faux 1", False),
                ("Faux 2", False),
                ("Faux 3", False),
            ],
            explanation=f"Explication {n}.",
            source_document_id=course.pk if course else None,
            source_page=n,
        )
        for n in range(1, count + 1)
    ]
    return create_generated_quiz(
        owner=owner,
        locker_id=locker.pk,
        title="QCM Suites",
        questions=questions,
        documents=[course] if course else [],
        ai_job=None,
    )


@pytest.fixture
def quiz(verified_user, locker, course):
    return build_quiz(verified_user, locker, course)


def questions(quiz):
    return list(quiz.questions.all())


def right(question):
    return question.choices.get(is_correct=True)


def wrong(question):
    return question.choices.filter(is_correct=False).first()


def post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_X_CSRFTOKEN=CSRF_SECRET)


def answer(client, attempt_id, question, choice):
    return client.put(
        reverse("quizzes:answer", args=[attempt_id, question.pk]),
        {"choice_id": choice.pk},
        format="json",
        HTTP_X_CSRFTOKEN=CSRF_SECRET,
    )


def start(client, quiz):
    return post(client, reverse("quizzes:attempts", args=[quiz.pk]))


def submit(client, attempt_id):
    return post(client, reverse("quizzes:submit", args=[attempt_id]))


def assert_no_secret(response):
    text = response.content.decode()
    for secret in SECRETS:
        assert secret not in text, secret


# --- List and play -----------------------------------------------------------


def test_the_locker_lists_its_quizzes(logged_client, locker, quiz):
    response = logged_client.get(reverse("lockers:quizzes", args=[locker.pk]))

    assert response.status_code == 200
    [item] = response.json()
    assert item["title"] == "QCM Suites"
    assert item["question_count"] == 3
    assert item["in_progress"] is False
    assert item["last_attempt"] is None


def test_playing_never_reveals_the_answers(logged_client, quiz):
    response = logged_client.get(reverse("quizzes:detail", args=[quiz.pk]))

    assert response.status_code == 200
    assert len(response.json()["questions"]) == 3
    assert len(response.json()["questions"][0]["choices"]) == 4
    assert_no_secret(response)


def test_someone_elses_quiz_is_not_found(logged_client, other_user):
    other_locker = Subject.objects.create(
        owner=other_user, name="Maths", color="#4338ca"
    )
    other_quiz = build_quiz(other_user, other_locker, None)

    assert (
        logged_client.get(reverse("quizzes:detail", args=[other_quiz.pk])).status_code
        == 404
    )
    assert start(logged_client, other_quiz).status_code == 404


# --- Attempt in progress -----------------------------------------------------


def test_starting_twice_resumes_the_same_attempt(logged_client, quiz):
    first = start(logged_client, quiz)
    second = start(logged_client, quiz)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["question_count"] == 3


def test_answers_are_saved_and_can_be_changed(logged_client, quiz):
    attempt_id = start(logged_client, quiz).json()["id"]
    first = questions(quiz)[0]

    assert answer(logged_client, attempt_id, first, wrong(first)).status_code == 200
    changed = answer(logged_client, attempt_id, first, right(first))
    assert changed.json()["answers"] == {str(first.pk): right(first).pk}

    state = logged_client.get(reverse("quizzes:attempt", args=[attempt_id]))
    assert state.json()["answers"] == {str(first.pk): right(first).pk}
    assert_no_secret(state)


def test_a_choice_of_another_question_is_refused(logged_client, quiz):
    attempt_id = start(logged_client, quiz).json()["id"]
    first, second, _ = questions(quiz)

    response = answer(logged_client, attempt_id, first, right(second))

    assert response.status_code == 400


def test_a_question_of_another_quiz_is_not_found(
    logged_client, verified_user, locker, quiz
):
    other = build_quiz(verified_user, locker, None)
    attempt_id = start(logged_client, quiz).json()["id"]
    foreign = questions(other)[0]

    assert answer(logged_client, attempt_id, foreign, right(foreign)).status_code == 404


def test_answering_requires_the_csrf_token(logged_client, quiz):
    attempt_id = start(logged_client, quiz).json()["id"]
    first = questions(quiz)[0]

    response = logged_client.put(
        reverse("quizzes:answer", args=[attempt_id, first.pk]),
        {"choice_id": right(first).pk},
        format="json",
    )

    assert response.status_code == 403


# --- Submitting --------------------------------------------------------------


def test_submitting_gives_the_score_and_the_corrections(logged_client, quiz, course):
    attempt_id = start(logged_client, quiz).json()["id"]
    first, second, _third = questions(quiz)
    answer(logged_client, attempt_id, first, right(first))
    answer(logged_client, attempt_id, second, wrong(second))
    # The third question is left without an answer.

    result = submit(logged_client, attempt_id).json()

    assert (result["score"], result["max_score"], result["percentage"]) == (1, 3, 33)
    q1, q2, q3 = result["questions"]
    assert q1["is_correct"] is True
    assert q2["is_correct"] is False
    assert q2["selected_choice_id"] == wrong(second).pk
    assert q2["correct_choice_id"] == right(second).pk
    assert q2["explanation"] == "Explication 2."
    assert q3["selected_choice_id"] is None
    assert q3["is_correct"] is False
    assert q1["source"]["course_id"] == course.pk
    assert q1["source"]["url"].endswith("#page=1")


def test_submitting_twice_gives_the_same_result(logged_client, quiz):
    attempt_id = start(logged_client, quiz).json()["id"]
    first = questions(quiz)[0]
    answer(logged_client, attempt_id, first, right(first))

    once = submit(logged_client, attempt_id).json()
    twice = submit(logged_client, attempt_id).json()

    assert twice["score"] == once["score"]
    assert twice["finished_at"] == once["finished_at"]


def test_answers_cannot_change_after_submitting(logged_client, quiz):
    attempt_id = start(logged_client, quiz).json()["id"]
    first = questions(quiz)[0]
    submit(logged_client, attempt_id)

    response = answer(logged_client, attempt_id, first, right(first))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "attempt_finished"


def test_a_finished_attempt_lets_a_new_one_start(logged_client, locker, quiz):
    attempt_id = start(logged_client, quiz).json()["id"]
    submit(logged_client, attempt_id)

    new = start(logged_client, quiz)

    assert new.status_code == 201
    assert new.json()["id"] != attempt_id
    listed = logged_client.get(reverse("lockers:quizzes", args=[locker.pk])).json()[0]
    assert listed["in_progress"] is True
    assert listed["last_attempt"]["id"] == attempt_id


def test_a_deleted_course_leaves_the_correction_without_a_link(
    logged_client, quiz, course
):
    attempt_id = start(logged_client, quiz).json()["id"]
    course.delete()

    result = submit(logged_client, attempt_id).json()

    assert result["questions"][0]["source"] is None


def test_someone_elses_attempt_is_not_found(logged_client, other_user):
    other_locker = Subject.objects.create(
        owner=other_user, name="Maths", color="#4338ca"
    )
    other_quiz = build_quiz(other_user, other_locker, None)
    attempt = QuizAttempt.objects.create(quiz=other_quiz, user=other_user, max_score=3)

    assert (
        logged_client.get(reverse("quizzes:attempt", args=[attempt.pk])).status_code
        == 404
    )
    assert submit(logged_client, attempt.pk).status_code == 404
    assert Quiz.objects.count() == 1
