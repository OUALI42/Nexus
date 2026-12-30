import json

import pytest
from django.urls import reverse

from apps.ai import services
from apps.ai.llm import LLMInvalidOutput, LLMRejected
from apps.ai.llm.base import LLMClient, LLMResponse
from apps.ai.models import AIJob
from apps.ai.quotas import reserve_generation
from apps.ai.serializers import AIJobSerializer
from apps.ai.services import QUIZ_COURSES_GONE, QUIZ_INVALID, run_quiz_generation
from apps.core.testing import CSRF_SECRET
from apps.documents.models import Document
from apps.documents.tests.helpers import make_ready_course
from apps.quizzes.models import Quiz
from apps.quizzes.services import InvalidQuiz, create_generated_quiz
from apps.subjects.models import Subject

pytestmark = pytest.mark.django_db


# --- Helpers -----------------------------------------------------------------


def quiz_json(count, *, title="QCM Suites"):
    question = {
        "statement": "Une suite croissante et majorée…",
        "choices": ["converge", "diverge", "est constante", "est négative"],
        "answer": 0,
        "explanation": "C'est le théorème de la limite monotone.",
        "source": {"course": 1, "page": 1},
    }
    return json.dumps({"title": title, "questions": [question] * count})


class ScriptedClient(LLMClient):
    """Answers the given contents, one per call."""

    def __init__(self, *contents):
        self.contents = list(contents)
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        return LLMResponse(
            content=self.contents.pop(0),
            prompt_tokens=100,
            completion_tokens=50,
            model="scripted",
        )


@pytest.fixture
def course(verified_user, locker):
    return make_ready_course(verified_user, locker)


def reserve(user, locker, courses, count=3):
    return reserve_generation(
        user,
        AIJob.Kind.QUIZ_GENERATION,
        job_input={
            "locker_id": locker.pk,
            "document_ids": [c.pk for c in courses],
            "question_count": count,
        },
    )


def use_client(monkeypatch, client):
    monkeypatch.setattr(services, "get_llm_client", lambda: client)
    return client


# --- Service -----------------------------------------------------------------


def test_a_valid_answer_creates_the_quiz(monkeypatch, verified_user, locker, course):
    use_client(monkeypatch, ScriptedClient(quiz_json(3)))
    job = reserve(verified_user, locker, [course])

    run_quiz_generation(job.pk)

    job.refresh_from_db()
    quiz = Quiz.objects.get(ai_job=job)
    assert job.status == AIJob.Status.SUCCEEDED
    assert AIJobSerializer(job).data["quiz_id"] == quiz.pk
    assert quiz.subject == locker
    assert list(quiz.documents.all()) == [course]
    assert quiz.questions.count() == 3
    for question in quiz.questions.all():
        assert question.choices.count() == 4
        assert question.choices.filter(is_correct=True).count() == 1
        assert question.source_document == course
        assert question.source_page == 1


def test_an_invalid_answer_is_retried_once(monkeypatch, verified_user, locker, course):
    client = use_client(monkeypatch, ScriptedClient("pas du JSON", quiz_json(3)))
    job = reserve(verified_user, locker, [course])

    run_quiz_generation(job.pk)

    job.refresh_from_db()
    assert client.calls == 2
    assert job.status == AIJob.Status.SUCCEEDED
    # Both calls are counted.
    assert (job.prompt_tokens, job.completion_tokens) == (200, 100)


def test_an_answer_cut_by_the_token_limit_is_retried(
    monkeypatch, verified_user, locker, course
):
    class TruncatingOnce(LLMClient):
        def __init__(self):
            self.calls = 0

        def complete(self, request):
            self.calls += 1
            if self.calls == 1:
                # What OllamaClient raises when done_reason == "length".
                raise LLMInvalidOutput("output truncated")
            return LLMResponse(
                content=quiz_json(3), prompt_tokens=100, completion_tokens=50, model="t"
            )

    client = use_client(monkeypatch, TruncatingOnce())
    job = reserve(verified_user, locker, [course])

    run_quiz_generation(job.pk)

    job.refresh_from_db()
    assert client.calls == 2
    assert job.status == AIJob.Status.SUCCEEDED


def test_two_invalid_answers_fail_clearly(monkeypatch, verified_user, locker, course):
    client = use_client(monkeypatch, ScriptedClient(quiz_json(1), "pas du JSON"))
    job = reserve(verified_user, locker, [course])

    run_quiz_generation(job.pk)

    job.refresh_from_db()
    assert client.calls == 2
    assert job.status == AIJob.Status.FAILED
    assert job.error == QUIZ_INVALID
    assert not Quiz.objects.filter(ai_job=job).exists()
    # Tokens were consumed: this failure counts in the quota.
    assert job.prompt_tokens == 200


def test_a_provider_refusal_fails_without_retry(
    monkeypatch, verified_user, locker, course
):
    class RefusingClient(LLMClient):
        def complete(self, request):
            raise LLMRejected("HTTP 400")

    use_client(monkeypatch, RefusingClient())
    job = reserve(verified_user, locker, [course])

    run_quiz_generation(job.pk)

    job.refresh_from_db()
    assert job.status == AIJob.Status.FAILED
    assert job.error == LLMRejected.message


def test_a_course_gone_before_the_run_fails_clearly(
    monkeypatch, verified_user, locker, course
):
    client = use_client(monkeypatch, ScriptedClient(quiz_json(3)))
    job = reserve(verified_user, locker, [course])
    course.delete()

    run_quiz_generation(job.pk)

    job.refresh_from_db()
    assert job.error == QUIZ_COURSES_GONE
    assert client.calls == 0


def test_running_twice_creates_a_single_quiz(
    monkeypatch, verified_user, locker, course
):
    use_client(monkeypatch, ScriptedClient(quiz_json(3), quiz_json(3)))
    job = reserve(verified_user, locker, [course])

    run_quiz_generation(job.pk)
    run_quiz_generation(job.pk)

    assert Quiz.objects.filter(ai_job=job).count() == 1


@pytest.mark.parametrize(
    "choices",
    [[("A", False), ("B", False)], [("A", True), ("B", True)], [("A", True)]],
    ids=["no-right-answer", "two-right-answers", "one-choice"],
)
def test_the_quiz_service_refuses_a_broken_question(verified_user, locker, choices):
    class Item:
        statement = "?"
        explanation = ""
        source_document_id = None
        source_page = None

    Item.choices = choices

    with pytest.raises(InvalidQuiz):
        create_generated_quiz(
            owner=verified_user,
            locker_id=locker.pk,
            title="QCM",
            questions=[Item()],
            documents=[],
            ai_job=None,
        )
    assert not Quiz.objects.exists()


# --- API ---------------------------------------------------------------------


def generation_url(locker):
    return reverse("lockers:quiz_generations", args=[locker.pk])


def start(client, locker, payload):
    return client.post(
        generation_url(locker), payload, format="json", HTTP_X_CSRFTOKEN=CSRF_SECRET
    )


def test_starting_a_generation_queues_a_job(
    logged_client, locker, course, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks() as callbacks:
        response = start(
            logged_client, locker, {"course_ids": [course.pk], "question_count": 5}
        )

    assert response.status_code == 202
    job = AIJob.objects.get(public_id=response.json()["id"])
    assert job.kind == AIJob.Kind.QUIZ_GENERATION
    assert job.input == {
        "locker_id": locker.pk,
        "document_ids": [course.pk],
        "question_count": 5,
    }
    assert len(callbacks) == 1


def test_the_queued_task_really_creates_the_quiz(
    monkeypatch, logged_client, locker, course, django_capture_on_commit_callbacks
):
    # execute=True runs the task (Celery is eager in tests): route -> task -> quiz.
    use_client(monkeypatch, ScriptedClient(quiz_json(3)))

    with django_capture_on_commit_callbacks(execute=True):
        response = start(
            logged_client, locker, {"course_ids": [course.pk], "question_count": 3}
        )

    job = AIJob.objects.get(public_id=response.json()["id"])
    assert job.status == AIJob.Status.SUCCEEDED
    assert Quiz.objects.filter(ai_job=job, subject=locker).count() == 1


def test_someone_elses_locker_is_not_found(logged_client, other_user):
    other_locker = Subject.objects.create(
        owner=other_user, name="Maths", color="#4338ca"
    )
    course = make_ready_course(other_user, other_locker)

    response = start(
        logged_client, other_locker, {"course_ids": [course.pk], "question_count": 5}
    )

    assert response.status_code == 404


def test_a_course_from_another_locker_is_refused(logged_client, verified_user, locker):
    elsewhere = Subject.objects.create(
        owner=verified_user, name="Physique", color="#0e7490"
    )
    course = make_ready_course(verified_user, elsewhere)

    response = start(
        logged_client, locker, {"course_ids": [course.pk], "question_count": 5}
    )

    assert response.status_code == 400
    assert "course_ids" in response.json()["error"]["details"]


def test_a_course_still_being_analysed_is_named(logged_client, verified_user, locker):
    course = make_ready_course(
        verified_user, locker, title="Séries", status=Document.Status.PROCESSING
    )

    response = start(
        logged_client, locker, {"course_ids": [course.pk], "question_count": 5}
    )

    assert response.status_code == 409
    assert response.json()["error"]["message"].startswith("« Séries » :")


@pytest.mark.parametrize(
    "payload",
    [
        {"course_ids": [], "question_count": 5},
        {"course_ids": [1, 1], "question_count": 5},
        {"course_ids": [1], "question_count": 2},
        {"course_ids": [1], "question_count": 11},
    ],
    ids=["no-course", "same-course-twice", "too-few-questions", "too-many-questions"],
)
def test_invalid_choices_are_refused(logged_client, locker, payload):
    response = start(logged_client, locker, payload)

    assert response.status_code == 400


def test_the_quiz_quota_is_enforced(logged_client, locker, course, monkeypatch):
    from apps.ai import quotas

    monkeypatch.setattr(quotas, "daily_limit", lambda user, kind: 0)

    response = start(
        logged_client, locker, {"course_ids": [course.pk], "question_count": 5}
    )

    assert response.status_code == 429
    assert "QCM générés" in response.json()["error"]["message"]


def test_the_quota_route_also_gives_the_quiz_quota(
    logged_client, verified_user, locker
):
    reserve(verified_user, locker, [])

    quiz = logged_client.get(reverse("ai:quota"), {"kind": "quiz"}).json()
    sheet = logged_client.get(reverse("ai:quota")).json()

    assert quiz["used"] == 1
    assert sheet["used"] == 0
    assert logged_client.get(reverse("ai:quota"), {"kind": "x"}).status_code == 400


def test_the_quiz_limits_come_from_the_server(logged_client, locker, course, settings):
    settings.QUIZ_MAX_QUESTIONS = 6

    quota = logged_client.get(reverse("ai:quota"), {"kind": "quiz"}).json()
    too_many = start(
        logged_client, locker, {"course_ids": [course.pk], "question_count": 7}
    )

    assert (quota["min_questions"], quota["max_questions"]) == (3, 6)
    assert "max_questions" not in logged_client.get(reverse("ai:quota")).json()
    assert too_many.status_code == 400
