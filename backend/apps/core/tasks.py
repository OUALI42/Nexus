from celery import shared_task


@shared_task
def ping() -> str:
    """Checks that the worker receives and runs tasks."""
    return "pong"
