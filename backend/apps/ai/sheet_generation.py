import html
import json
import re
import secrets
from collections.abc import Sequence
from dataclasses import dataclass

from rest_framework import serializers

from .llm import LLMInvalidOutput, LLMRequest
from .prompts import current_prompt
from .tokens import CHARS_PER_TOKEN, estimate_tokens

# Room left for the opening/closing tags and page markers.
ENVELOPE_TOKENS = 100

TRUNCATION_NOTE = "Ce cours étant long, seules ses premières pages ont été utilisées pour cette fiche."

_COURSE_TAG = re.compile(r"<(/?)cours", re.IGNORECASE)
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


# --- Request -----------------------------------------------------------------


@dataclass(frozen=True)
class SheetRequest:
    request: LLMRequest
    prompt_id: str
    truncated: bool
    last_page: int


def _neutralize(text: str) -> str:
    # A course cannot open or close a <cours...> block, whatever the identifier.
    return _COURSE_TAG.sub(r"‹\1cours", text)


def build_sheet_request(
    pages: Sequence[tuple[int, str]],
    *,
    max_input_tokens: int,
    max_output_tokens: int,
) -> SheetRequest:
    """`pages` = (page number, text), in order. Keeps whole pages within the budget."""
    prompt = current_prompt("sheet_generation")
    budget = max_input_tokens - estimate_tokens(prompt.text) - ENVELOPE_TOKENS

    blocks: list[str] = []
    used = 0
    truncated = False
    last_page = 0
    for number, text in pages:
        if not text.strip():
            continue
        block = f"[Page {number}]\n{_neutralize(text)}"
        cost = estimate_tokens(block)
        if used + cost > budget:
            truncated = True
            if not blocks:
                # Even the first page is too long: keep its beginning.
                blocks.append(block[: max(budget, 0) * CHARS_PER_TOKEN])
                last_page = number
            break
        blocks.append(block)
        used += cost
        last_page = number

    # Random, per request: the course cannot guess it to close the block itself.
    tag = f"cours-{secrets.token_hex(8)}"
    course = "\n\n".join(blocks)
    user = f"Voici le cours à résumer.\n\n<{tag}>\n{course}\n</{tag}>"

    return SheetRequest(
        request=LLMRequest(
            system=prompt.text, user=user, max_output_tokens=max_output_tokens
        ),
        prompt_id=prompt.id,
        truncated=truncated,
        last_page=last_page,
    )


# --- Response ----------------------------------------------------------------


class _DefinitionSerializer(serializers.Serializer):
    term = serializers.CharField(max_length=100)
    definition = serializers.CharField(max_length=400)


class _GeneratedSheetSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=80)
    key_points = serializers.ListField(
        child=serializers.CharField(max_length=300), min_length=1, max_length=10
    )
    definitions = _DefinitionSerializer(many=True, max_length=10)
    examples = serializers.ListField(
        child=serializers.CharField(max_length=400), max_length=5
    )


@dataclass(frozen=True)
class GeneratedSheet:
    title: str
    key_points: list[str]
    definitions: list[tuple[str, str]]
    examples: list[str]


def parse_sheet_output(content: str) -> GeneratedSheet:
    """The model output is untrusted: strict schema, or rejected."""
    try:
        # Some models wrap JSON in a Markdown code block despite the instructions.
        data = json.loads(_CODE_FENCE.sub("", content.strip()))
    except ValueError as exc:
        raise LLMInvalidOutput("not valid JSON") from exc

    serializer = _GeneratedSheetSerializer(data=data)
    if not serializer.is_valid():
        # Field names only: the values may be long or contain student data.
        raise LLMInvalidOutput(f"invalid fields: {sorted(serializer.errors)}")

    values = serializer.validated_data
    return GeneratedSheet(
        title=values["title"],
        key_points=values["key_points"],
        definitions=[
            (item["term"], item["definition"]) for item in values["definitions"]
        ],
        examples=values["examples"],
    )


def render_sheet_html(sheet: GeneratedSheet, *, truncated: bool) -> str:
    """Every value is escaped: the model never writes HTML itself."""
    escape = html.escape
    parts = ["<h2>Points clés</h2><ul>"]
    parts += [f"<li>{escape(point)}</li>" for point in sheet.key_points]
    parts.append("</ul>")

    if sheet.definitions:
        parts.append("<h2>Définitions</h2><ul>")
        parts += [
            f"<li><strong>{escape(term)}</strong> : {escape(definition)}</li>"
            for term, definition in sheet.definitions
        ]
        parts.append("</ul>")

    if sheet.examples:
        parts.append("<h2>Exemples</h2><ul>")
        parts += [f"<li>{escape(example)}</li>" for example in sheet.examples]
        parts.append("</ul>")

    if truncated:
        parts.append(f"<p><em>{escape(TRUNCATION_NOTE)}</em></p>")
    return "".join(parts)
