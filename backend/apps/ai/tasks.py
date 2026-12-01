from celery import shared_task

from .services import run_sheet_generation


@shared_task
def generate_sheet_task(job_id: int) -> None:
    # Only the job id travels through Redis: never the course content.
    run_sheet_generation(job_id)
