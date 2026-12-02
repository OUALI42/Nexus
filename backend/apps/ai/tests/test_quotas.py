from datetime import timedelta

import pytest

from apps.ai.exceptions import QuotaExceeded
from apps.ai.models import AIJob
from apps.ai.quotas import (
    daily_sheet_limit,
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
