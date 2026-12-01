from celery import shared_task
from django.conf import settings

from .services import run_sheet_generation


@shared_task(
    soft_time_limit=settings.SHEET_GENERATION_SOFT_TIME_LIMIT,
    time_limit=settings.SHEET_GENERATION_TIME_LIMIT,
)
def generate_sheet_task(job_id: int) -> None:
    # Only the job id travels through Redis: never the course content.
    run_sheet_generation(job_id)
