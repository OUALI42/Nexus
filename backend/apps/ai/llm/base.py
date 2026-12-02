from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMRequest:
    system: str
    user: str
    max_output_tokens: int
    # Asks the provider for a JSON object (validated by us afterwards anyway).
    json_mode: bool = True


@dataclass(frozen=True)
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    model: str


class LLMError(Exception):
    """Provider failure. `message` is safe to show to the student."""

    retryable = False
    message = "Le service d'IA a rencontré une erreur. Réessaie plus tard."

    def __init__(self, detail: str = ""):
        # `detail` is for the logs only: never shown, never contains the API key.
        self.detail = detail
        super().__init__(detail or self.message)


class LLMTimeout(LLMError):
    retryable = True
    message = (
        "Le service d'IA met trop de temps à répondre. Réessaie dans quelques minutes."
    )


class LLMRateLimited(LLMError):
    retryable = True
    message = "Le service d'IA est très sollicité. Réessaie dans quelques minutes."

    def __init__(self, detail: str = "", retry_after: float | None = None):
        super().__init__(detail)
        self.retry_after = retry_after


class LLMUnavailable(LLMError):
    retryable = True
    message = "Le service d'IA est momentanément indisponible. Réessaie plus tard."


class LLMRejected(LLMError):
    retryable = False
    message = "Le service d'IA a refusé la demande."


class LLMInvalidOutput(LLMError):
    """The provider answered, but not in the expected format."""

    retryable = False
    message = (
        "L'IA a produit une réponse inutilisable. Réessaie dans quelques instants."
    )


class LLMClient(ABC):
    """The only AI entry point of the application: providers are interchangeable."""

    @abstractmethod
    def complete(self, request: LLMRequest) -> LLMResponse: ...
