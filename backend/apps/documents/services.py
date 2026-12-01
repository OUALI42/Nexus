import logging
from pathlib import Path

from celery.exceptions import SoftTimeLimitExceeded
from django.db import transaction

from apps.ai.tokens import estimate_tokens

from .extraction import ExtractionError, extract_pages
from .models import Chunk, Document
from .validators import sha256_of

logger = logging.getLogger(__name__)

MAX_TITLE_LENGTH = 255
PDF_MIME_TYPE = "application/pdf"


def title_from(filename: str) -> str:
    """Display title: the original name without its extension (never used on disk)."""
    return Path(filename).stem.strip()[:MAX_TITLE_LENGTH] or "Cours sans titre"


def upload_course(locker, uploaded) -> Document:
    original_max = Document._meta.get_field("original_filename").max_length
    document = Document(
        owner=locker.owner,
        subject=locker,
        title=title_from(uploaded.name),
        original_filename=Path(uploaded.name).name[:original_max],
        # Proven by the signature check, not taken from the client.
        mime_type=PDF_MIME_TYPE,
        size_bytes=uploaded.size,
        sha256=sha256_of(uploaded),
        kind="course",
    )
    # upload_to (S1) replaces the name with a random UUID.
    document.file.save(uploaded.name, uploaded, save=False)
    try:
        document.save()
    except Exception:
        # The file is already on disk: don't leave an orphan behind.
        document.file.delete(save=False)
        raise

    # After COMMIT: otherwise the worker could look for a row not saved yet.
    from .tasks import ingest_document_task

    transaction.on_commit(lambda: ingest_document_task.delay(document.pk))
    return document


def _mark_failed(document_id: int, message: str) -> None:
    Document.objects.filter(pk=document_id).update(
        status=Document.Status.FAILED, error_message=message
    )


def ingest_document(document_id: int) -> None:
    """Extracts the text of a PDF, page by page. Safe to run twice."""
    document = Document.objects.filter(pk=document_id).first()
    if document is None or document.status == Document.Status.READY:
        return  # deleted meanwhile, or already done (task re-delivered)

    Document.objects.filter(pk=document_id).update(
        status=Document.Status.PROCESSING, error_message=""
    )
    try:
        with document.file.open("rb") as file:
            pages = extract_pages(file)
    except ExtractionError as exc:
        _mark_failed(document_id, exc.message)
        return
    except SoftTimeLimitExceeded:
        _mark_failed(document_id, ExtractionError("timeout").message)
        return
    except Exception:
        logger.exception(
            "Document ingestion failed", extra={"document_id": document_id}
        )
        _mark_failed(document_id, ExtractionError("unexpected").message)
        return

    with transaction.atomic():
        # A re-run replaces the previous pages instead of duplicating them.
        Chunk.objects.filter(document_id=document_id).delete()
        Chunk.objects.bulk_create(
            Chunk(
                document_id=document_id,
                position=index,
                page_number=index + 1,
                content=text,
                token_count=estimate_tokens(text),
            )
            for index, text in enumerate(pages)
        )
        Document.objects.filter(pk=document_id).update(
            status=Document.Status.READY, page_count=len(pages), error_message=""
        )
