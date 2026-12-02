from celery import shared_task

from .services import ingest_document


@shared_task
def ingest_document_task(document_id: int) -> None:
    # Only the id travels through Redis: never the file or its content.
    ingest_document(document_id)
