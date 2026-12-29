from datetime import timedelta

import pytest

from apps.ai.exceptions import QuotaExceeded
from apps.ai.models import AIJob
from apps.ai.quotas import (
    daily_limit,
    daily_sheet_limit,
    generations_today,
    reserve_generation,
    reserve_sheet_generation,
    sheet_generations_today,
    start_of_today,
)
from apps.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db


def subscribe(user, code: str) -> None:
    Subscription.objects.update_or_create(
        user=user, defaults={"plan": Plan.objects.get(code=code)}
    )


def sheet_job(user, **fields) -> AIJob:
    return AIJob.objects.create(user=user, kind=AIJob.Kind.SHEET_GENERATION, **fields)


def test_each_plan_has_its_daily_limit():
    limits = dict(Plan.objects.values_list("code", "daily_sheet_generations"))

    assert limits == {"basic": 3, "intermediate": 10, "premium": 30}


def test_the_limit_follows_the_plan(user):
    subscribe(user, "premium")

    assert daily_sheet_limit(user) == 30


def test_only_todays_jobs_count(user):
    sheet_job(user)
    old = sheet_job(user)
    AIJob.objects.filter(pk=old.pk).update(
        created_at=start_of_today() - timedelta(minutes=1)
    )

    assert sheet_generations_today(user) == 1


def test_a_failure_counts_only_if_it_consumed_tokens(user):
    sheet_job(user, status=AIJob.Status.FAILED, prompt_tokens=0)
    sheet_job(user, status=AIJob.Status.FAILED, prompt_tokens=900)

    assert sheet_generations_today(user) == 1


def test_other_kinds_of_ai_jobs_do_not_count(user):
    AIJob.objects.create(user=user, kind=AIJob.Kind.QUIZ_GENERATION)

    assert sheet_generations_today(user) == 0


def test_a_reservation_records_a_queued_job(user):
    subscribe(user, "basic")

    job = reserve_sheet_generation(user, document_id=42)

    assert job.status == AIJob.Status.QUEUED
    assert job.input == {"document_id": 42}
    assert job.cost == 1


def test_the_quota_blocks_once_reached(user):
    subscribe(user, "basic")
    for _ in range(3):
        reserve_sheet_generation(user, document_id=1)

    with pytest.raises(QuotaExceeded) as error:
        reserve_sheet_generation(user, document_id=1)

    assert error.value.status_code == 429
    assert "3 fiches" in str(error.value.detail)
    assert AIJob.objects.filter(user=user).count() == 3


@pytest.fixture
def quiz_plan(verified_user):
    plan = Plan.objects.create(
        code="test-quiz",
        name="Test QCM",
        storage_quota_bytes=1,
        max_file_size_bytes=1,
        monthly_ai_credits=0,
        daily_sheet_generations=5,
        daily_quiz_generations=2,
    )
    Subscription.objects.update_or_create(user=verified_user, defaults={"plan": plan})
    return plan


@pytest.mark.django_db
def test_the_quiz_limit_comes_from_the_plan(verified_user, quiz_plan):
    assert daily_limit(verified_user, AIJob.Kind.QUIZ_GENERATION) == 2
    assert daily_limit(verified_user, AIJob.Kind.SHEET_GENERATION) == 5


@pytest.mark.django_db
def test_reserving_a_quiz_records_its_courses(verified_user, quiz_plan):
    job = reserve_generation(
        verified_user,
        AIJob.Kind.QUIZ_GENERATION,
        job_input={"document_ids": [7, 9], "question_count": 5},
    )

    assert job.kind == AIJob.Kind.QUIZ_GENERATION
    assert job.status == AIJob.Status.QUEUED
    assert job.input == {"document_ids": [7, 9], "question_count": 5}


@pytest.mark.django_db
def test_quizzes_and_sheets_have_separate_quotas(verified_user, quiz_plan):
    for _ in range(2):
        reserve_generation(verified_user, AIJob.Kind.QUIZ_GENERATION, job_input={})

    # Quiz quota used up, sheets untouched.
    assert generations_today(verified_user, AIJob.Kind.QUIZ_GENERATION) == 2
    assert generations_today(verified_user, AIJob.Kind.SHEET_GENERATION) == 0
    reserve_generation(verified_user, AIJob.Kind.SHEET_GENERATION, job_input={})


@pytest.mark.django_db
def test_the_quiz_quota_message_talks_about_quizzes(verified_user, quiz_plan):
    for _ in range(2):
        reserve_generation(verified_user, AIJob.Kind.QUIZ_GENERATION, job_input={})

    with pytest.raises(QuotaExceeded) as exc_info:
        reserve_generation(verified_user, AIJob.Kind.QUIZ_GENERATION, job_input={})

    assert str(exc_info.value.detail) == (
        "Tu as atteint ta limite de 2 QCM générés par jour. "
        "Elle se réinitialise à minuit."
    )
