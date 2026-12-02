from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.billing.models import Subscription

from .exceptions import QuotaExceeded
from .models import AIJob

# One credit per sheet, recorded for the monthly credits of ADR-008 (not enforced yet).
SHEET_GENERATION_COST = 1


def daily_sheet_limit(user) -> int:
    subscription = Subscription.objects.select_related("plan").filter(user=user).first()
    if subscription is None:
        return settings.DEFAULT_DAILY_SHEET_GENERATIONS
    return subscription.plan.daily_sheet_generations


def start_of_today():
    """Midnight in the project time zone (Paris), not in UTC."""
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


def sheet_generations_today(user) -> int:
    return (
        AIJob.objects.filter(
            user=user,
            kind=AIJob.Kind.SHEET_GENERATION,
            created_at__gte=start_of_today(),
        )
        # A failure that consumed nothing (provider down) is not charged.
        .exclude(status=AIJob.Status.FAILED, prompt_tokens=0).count()
    )


def reserve_sheet_generation(user, *, document_id: int) -> AIJob:
    """Checks the quota and records the job atomically. Raises QuotaExceeded."""
    with transaction.atomic():
        # Locks the student's row: two simultaneous clicks are handled one after
        # the other, so the second one sees the job created by the first.
        get_user_model().objects.select_for_update().get(pk=user.pk)

        limit = daily_sheet_limit(user)
        if sheet_generations_today(user) >= limit:
            raise QuotaExceeded(limit)

        return AIJob.objects.create(
            user=user,
            kind=AIJob.Kind.SHEET_GENERATION,
            status=AIJob.Status.QUEUED,
            cost=SHEET_GENERATION_COST,
            input={"document_id": document_id},
        )
