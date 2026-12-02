import logging
import re
from typing import BinaryIO

from celery.exceptions import SoftTimeLimitExceeded
from pypdf import PdfReader

logger = logging.getLogger(__name__)

MAX_PDF_PAGES = 500
# Average amount of real text per page below which the PDF is almost surely
# a scanned image (a scan has close to 0; even a short course page has dozens).
MIN_TEXT_CHARS_PER_PAGE = 20

MESSAGES = {
    "encrypted": (
        "Ce PDF est protégé par un mot de passe : retire la protection, "
        "puis dépose-le à nouveau."
    ),
    "corrupted": (
        "Ce PDF est endommagé et ne peut pas être lu. Essaie de l'exporter "
        "à nouveau depuis le logiciel d'origine."
    ),
    "scanned": "Ce PDF semble être une image scannée : le texte ne peut pas être lu.",
    "too_many_pages": (
        "Ce PDF compte plus de {max_pages} pages : découpe-le en plusieurs fichiers."
    ),
    "timeout": "L'analyse de ce PDF a pris trop de temps. Réessaie plus tard.",
    "unexpected": "L'analyse de ce PDF a échoué. Réessaie plus tard.",
}


class ExtractionError(Exception):
    """A failure the student can understand: `message` is safe to display."""

    def __init__(self, code: str, **params):
        self.code = code
        self.message = MESSAGES[code].format(**params)
        super().__init__(self.message)


def _clean(text: str) -> str:
    text = text.replace("\x00", "")  # null bytes sometimes produced by pypdf
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(file: BinaryIO) -> list[str]:
    """Returns the text of each page, in order (index 0 = page 1)."""
    try:
        reader = PdfReader(file)
        # Many course PDFs are encrypted only to block printing or copying,
        # with an empty opening password: those are still readable.
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("encrypted")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ExtractionError("too_many_pages", max_pages=MAX_PDF_PAGES)
        pages = [_clean(page.extract_text() or "") for page in reader.pages]
    except (ExtractionError, SoftTimeLimitExceeded):
        raise
    except Exception as exc:
        # pypdf raises many exception types on broken files.
        logger.info("Unreadable PDF: %s", exc.__class__.__name__)
        raise ExtractionError("corrupted") from exc

    text_chars = len(re.sub(r"\s", "", "".join(pages)))
    if text_chars < MIN_TEXT_CHARS_PER_PAGE * len(pages):
        raise ExtractionError("scanned")
    return pages
