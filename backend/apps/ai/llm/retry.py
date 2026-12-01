import logging
import random
import time

from .base import LLMClient, LLMError, LLMRateLimited, LLMRequest, LLMResponse

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
BASE_DELAY_SECONDS = 1.0
MAX_DELAY_SECONDS = 10.0


def _delay(attempt: int, error: LLMError) -> float:
    if isinstance(error, LLMRateLimited) and error.retry_after:
        return min(error.retry_after, MAX_DELAY_SECONDS)
    # Exponential backoff (1 s, 2 s…) plus jitter, so retries do not all hit at once.
    backoff = min(BASE_DELAY_SECONDS * 2 ** (attempt - 1), MAX_DELAY_SECONDS)
    # Not security-related: a predictable jitter is harmless here.
    return backoff + random.uniform(0, 0.5)  # noqa: S311


def complete_with_retry(client: LLMClient, request: LLMRequest) -> LLMResponse:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return client.complete(request)
        except LLMError as error:
            if not error.retryable or attempt == MAX_ATTEMPTS:
                raise
            delay = _delay(attempt, error)
            logger.warning(
                "LLM call failed, retrying",
                extra={"attempt": attempt, "error": error.detail, "delay": delay},
            )
            time.sleep(delay)
    raise AssertionError("unreachable")  # the loop always returns or raises
