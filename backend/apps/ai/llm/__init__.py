from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import (
    LLMClient,
    LLMError,
    LLMInvalidOutput,
    LLMRateLimited,
    LLMRejected,
    LLMRequest,
    LLMResponse,
    LLMTimeout,
    LLMUnavailable,
)
from .fake import FakeLLMClient
from .mistral import MistralClient
from .ollama import OllamaClient
from .retry import complete_with_retry

# Providers that send the course to a third party (must be disclosed to the student).
EXTERNAL_PROVIDERS = frozenset({"mistral"})


def is_external_provider() -> bool:
    return settings.LLM_PROVIDER in EXTERNAL_PROVIDERS


__all__ = [
    "FakeLLMClient",
    "LLMClient",
    "LLMError",
    "LLMInvalidOutput",
    "LLMRateLimited",
    "LLMRejected",
    "LLMRequest",
    "LLMResponse",
    "LLMTimeout",
    "LLMUnavailable",
    "complete_with_retry",
    "get_llm_client",
    "MistralClient",
    "OllamaClient",
    "is_external_provider",
]


def get_llm_client() -> LLMClient:
    """The only place that knows which provider is used."""
    if settings.LLM_PROVIDER == "fake":
        return FakeLLMClient()
    if settings.LLM_PROVIDER == "mistral":
        if not settings.MISTRAL_API_KEY:
            raise ImproperlyConfigured(
                "LLM_PROVIDER is 'mistral' but MISTRAL_API_KEY is empty."
            )
        return MistralClient(
            api_key=settings.MISTRAL_API_KEY,
            model=settings.MISTRAL_MODEL,
            url=settings.MISTRAL_API_URL,
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
    if settings.LLM_PROVIDER == "ollama":
        return OllamaClient(
            url=settings.OLLAMA_URL,
            model=settings.OLLAMA_MODEL,
            num_ctx=settings.OLLAMA_NUM_CTX,
            timeout=settings.OLLAMA_TIMEOUT_SECONDS,
        )
    raise ImproperlyConfigured(f"Unknown LLM_PROVIDER: {settings.LLM_PROVIDER!r}")
