from apps.core.tasks import ping
from config.celery import app


def test_a_task_runs_and_returns_its_result():
    # Eager mode (test settings): the task runs right away, in this process.
    assert ping.delay().get() == "pong"


def test_messages_are_json_only():
    # Pickle can execute code while reading a message: it must never be accepted.
    assert app.conf.task_serializer == "json"
    assert app.conf.accept_content == ["json"]


def test_a_lost_task_comes_back_only_after_the_longest_task(settings):
    longest = max(
        settings.CELERY_TASK_TIME_LIMIT,
        settings.SHEET_GENERATION_TIME_LIMIT,
        settings.QUIZ_GENERATION_TIME_LIMIT,
    )

    assert settings.CELERY_BROKER_TRANSPORT_OPTIONS["visibility_timeout"] > longest
