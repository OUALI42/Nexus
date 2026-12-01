import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.documents import services
from apps.documents.models import Document
from apps.documents.services import ingest_document, upload_course

from .helpers import blank_pdf, text_pdf, upload

pytestmark = pytest.mark.django_db


def course(locker, content: bytes) -> Document:
    return upload_course(
        locker, SimpleUploadedFile("cours.pdf", content, "application/pdf")
    )


def test_a_course_becomes_ready_with_one_chunk_per_page(locker):
    document = course(locker, text_pdf("Suites numériques ", "Séries numériques "))

    ingest_document(document.pk)

    document.refresh_from_db()
    assert document.status == Document.Status.READY
    assert document.page_count == 2
    chunks = list(document.chunks.order_by("position"))
    assert [chunk.page_number for chunk in chunks] == [1, 2]
    assert "Séries" in chunks[1].content
    assert chunks[0].token_count > 0


def test_a_failure_is_recorded_with_a_readable_reason(locker):
    document = course(locker, blank_pdf())

    ingest_document(document.pk)

    document.refresh_from_db()
    assert document.status == Document.Status.FAILED
    assert "image scannée" in document.error_message
    assert not document.chunks.exists()


def test_running_twice_does_not_duplicate_pages(locker):
    document = course(locker, text_pdf("Suites numériques "))
    ingest_document(document.pk)
    Document.objects.filter(pk=document.pk).update(status=Document.Status.PENDING)

    ingest_document(document.pk)

    assert document.chunks.count() == 1


def test_an_unexpected_error_shows_a_generic_message(locker, monkeypatch):
    document = course(locker, text_pdf("Suites numériques "))

    def explode(file):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(services, "extract_pages", explode)
    ingest_document(document.pk)

    document.refresh_from_db()
    assert document.status == Document.Status.FAILED
    assert "internal detail" not in document.error_message


def test_an_uploaded_course_is_analysed_in_the_background(
    logged_client, locker, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = upload(
            logged_client,
            reverse("lockers:courses", args=[locker.pk]),
            SimpleUploadedFile(
                "cours.pdf", text_pdf("Suites numériques "), "application/pdf"
            ),
        )

    document = Document.objects.get(pk=response.json()["id"])
    assert document.status == Document.Status.READY
    assert document.chunks.count() == 1
