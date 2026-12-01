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
from .retry import complete_with_retry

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
    raise ImproperlyConfigured(f"Unknown LLM_PROVIDER: {settings.LLM_PROVIDER!r}")
