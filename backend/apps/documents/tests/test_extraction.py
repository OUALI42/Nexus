from io import BytesIO

import pytest

from apps.documents import extraction
from apps.documents.extraction import ExtractionError, extract_pages

from .helpers import blank_pdf, encrypted_pdf, text_pdf


def extract(content: bytes) -> list[str]:
    return extract_pages(BytesIO(content))


def failure_code(content: bytes) -> str:
    with pytest.raises(ExtractionError) as error:
        extract(content)
    return error.value.code


def test_text_is_extracted_page_by_page():
    pages = extract(text_pdf("Suites numériques ", "Séries numériques "))

    assert len(pages) == 2
    assert "Suites" in pages[0]
    assert "Séries" in pages[1]


def test_a_password_protected_pdf_is_refused():
    assert failure_code(encrypted_pdf(user_password="secret")) == "encrypted"


def test_a_pdf_protected_only_against_copying_is_still_read():
    pages = extract(encrypted_pdf(user_password=""))

    assert "Cours protégé" in pages[0]


def test_a_pdf_without_text_is_considered_scanned():
    assert failure_code(blank_pdf()) == "scanned"


def test_a_corrupted_pdf_is_refused():
    assert failure_code(b"%PDF-1.4\n this is not a real PDF") == "corrupted"


def test_a_pdf_with_too_many_pages_is_refused(monkeypatch):
    monkeypatch.setattr(extraction, "MAX_PDF_PAGES", 1)

    assert failure_code(text_pdf("Page un ", "Page deux ")) == "too_many_pages"


def test_failure_messages_never_contain_technical_details():
    with pytest.raises(ExtractionError) as error:
        extract(b"%PDF-1.4\n this is not a real PDF")

    assert "Traceback" not in error.value.message
    assert "pypdf" not in error.value.message.lower()


def test_a_short_one_page_course_is_not_mistaken_for_a_scan():
    # About 30 characters: far from a scan, even if the document is short.
    pages = extract(text_pdf("Exercice 1 : calculer u(n). "))

    assert len(pages) == 1
