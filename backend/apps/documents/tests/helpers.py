from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from pypdf import PdfReader, PdfWriter

from apps.core.demo.pdf import build_pdf

# Django accepts an unmasked 32-char secret both in the cookie and the header.
CSRF_SECRET = "a" * 32


def pdf_file(name="Suites numériques.pdf"):
    return SimpleUploadedFile(
        name, build_pdf("Suites", ["Une suite..."]), "application/pdf"
    )


def upload(client, url, file, **extra):
    return client.post(
        url, {"file": file}, format="multipart", HTTP_X_CSRFTOKEN=CSRF_SECRET, **extra
    )


def _write(writer: PdfWriter) -> bytes:
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def text_pdf(*pages: str) -> bytes:
    """A real PDF with one page of text per argument."""
    writer = PdfWriter()
    for text in pages:
        writer.append(PdfReader(BytesIO(build_pdf(text, [text * 5]))))
    return _write(writer)


def blank_pdf() -> bytes:
    """Like a scanned document: pages without any text layer."""
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    return _write(writer)


def encrypted_pdf(user_password: str) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(BytesIO(text_pdf("Cours protégé"))))
    writer.encrypt(
        user_password=user_password, owner_password="owner-secret", algorithm="AES-256"
    )
    return _write(writer)
