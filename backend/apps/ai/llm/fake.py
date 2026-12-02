import json

from .base import LLMClient, LLMError, LLMRequest, LLMResponse

# A valid sheet in the JSON format the prompts will ask for (step 4).
DEFAULT_CONTENT = json.dumps(
    {
        "title": "Fiche de démonstration",
        "key_points": ["Premier point clé du cours.", "Deuxième point clé du cours."],
        "definitions": [{"term": "Notion", "definition": "Définition de la notion."}],
        "examples": ["Un exemple tiré du cours."],
    },
    ensure_ascii=False,
)


class FakeLLMClient(LLMClient):
    """Predictable, free, offline: used in tests and by default in development."""

    def __init__(self, content: str = DEFAULT_CONTENT, error: LLMError | None = None):
        self.content = content
        self.error = error
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return LLMResponse(
            content=self.content,
            prompt_tokens=len(request.system + request.user) // 4,
            completion_tokens=len(self.content) // 4,
            model="fake",
        )
