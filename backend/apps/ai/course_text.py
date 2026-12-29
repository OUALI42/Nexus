"""Shared protections for sending a course to a model (ADR-032)."""

import json
import re
import secrets

from .llm import LLMInvalidOutput

# Room left for the opening/closing tags and page markers.
ENVELOPE_TOKENS = 100

_COURSE_TAG = re.compile(r"<(/?)cours", re.IGNORECASE)
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def neutralize(text: str) -> str:
    # A course cannot open or close a <cours...> block, whatever the identifier.
    return _COURSE_TAG.sub(r"‹\1cours", text)


def new_course_tag() -> str:
    # Random, per request: the course cannot guess it to close the block itself.
    return f"cours-{secrets.token_hex(8)}"


def load_model_json(content: str):
    """The model output is untrusted: valid JSON, or rejected."""
    try:
        # Some models wrap JSON in a Markdown code block despite the instructions.
        return json.loads(_CODE_FENCE.sub("", content.strip()))
    except ValueError as exc:
        raise LLMInvalidOutput("not valid JSON") from exc
