from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.billing.models import Subscription

from .exceptions import QuotaExceeded
from .models import AIJob

# One credit per generation, recorded for the monthly credits of ADR-008 (not enforced yet).
GENERATION_COST = 1

# For each kind of generation: plan field, fallback setting, and its name for the student.
_DAILY_LIMITS = {
    AIJob.Kind.SHEET_GENERATION: (
        "daily_sheet_generations",
        "DEFAULT_DAILY_SHEET_GENERATIONS",
        "fiches générées",
    ),
    AIJob.Kind.QUIZ_GENERATION: (
        "daily_quiz_generations",
        "DEFAULT_DAILY_QUIZ_GENERATIONS",
        "QCM générés",
    ),
}


def start_of_today():
    """Midnight in the project time zone (Paris), not in UTC."""
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


def daily_limit(user, kind: str) -> int:
    plan_field, default_setting, _ = _DAILY_LIMITS[kind]
    subscription = Subscription.objects.select_related("plan").filter(user=user).first()
    if subscription is None:
        return getattr(settings, default_setting)
    return getattr(subscription.plan, plan_field)


def generations_today(user, kind: str) -> int:
    return (
        AIJob.objects.filter(user=user, kind=kind, created_at__gte=start_of_today())
        # A failure that consumed nothing (provider down) is not charged.
        .exclude(status=AIJob.Status.FAILED, prompt_tokens=0).count()
    )


def reserve_generation(user, kind: str, *, job_input: dict) -> AIJob:
    """Checks the quota and records the job atomically. Raises QuotaExceeded."""
    with transaction.atomic():
        # Locks the student's row: two simultaneous clicks are handled one after
        # the other, so the second one sees the job created by the first.
        get_user_model().objects.select_for_update().get(pk=user.pk)

        limit = daily_limit(user, kind)
        if generations_today(user, kind) >= limit:
            raise QuotaExceeded(limit, _DAILY_LIMITS[kind][2])

        return AIJob.objects.create(
            user=user,
            kind=kind,
            status=AIJob.Status.QUEUED,
            cost=GENERATION_COST,
            input=job_input,
        )


# --- Sheets -------------------------------------------------------------


def daily_sheet_limit(user) -> int:
    return daily_limit(user, AIJob.Kind.SHEET_GENERATION)


def sheet_generations_today(user) -> int:
    return generations_today(user, AIJob.Kind.SHEET_GENERATION)


def reserve_sheet_generation(user, *, document_id: int) -> AIJob:
    return reserve_generation(
        user, AIJob.Kind.SHEET_GENERATION, job_input={"document_id": document_id}
    )
