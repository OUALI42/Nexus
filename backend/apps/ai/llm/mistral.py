import logging
import time

import httpx

from .base import (
    LLMClient,
    LLMRateLimited,
    LLMRejected,
    LLMRequest,
    LLMResponse,
    LLMTimeout,
    LLMUnavailable,
)

logger = logging.getLogger(__name__)

# Low temperature: a revision sheet must stay faithful to the course.
TEMPERATURE = 0.2


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers["Retry-After"])
    except (KeyError, ValueError):
        return None


class MistralClient(LLMClient):
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        url: str,
        timeout: float,
        transport: httpx.BaseTransport | None = None,
    ):
        self._api_key = api_key
        self._model = model
        self._url = url
        self._timeout = httpx.Timeout(timeout, connect=10)
        # Injected by the tests: no network access.
        self._transport = transport

    def complete(self, request: LLMRequest) -> LLMResponse:
        payload = {
            "model": self._model,
            "temperature": TEMPERATURE,
            "max_tokens": request.max_output_tokens,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}

        started = time.monotonic()
        try:
            with httpx.Client(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = client.post(
                    self._url,
                    json=payload,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
        except httpx.TimeoutException as exc:
            raise LLMTimeout("timeout") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailable(exc.__class__.__name__) from exc

        # Status and duration only: never the prompt (student data) nor the key.
        logger.info(
            "Mistral call",
            extra={
                "status": response.status_code,
                "duration_ms": round((time.monotonic() - started) * 1000),
            },
        )

        if response.status_code == 429:
            raise LLMRateLimited("HTTP 429", retry_after=_retry_after(response))
        if response.status_code >= 500:
            raise LLMUnavailable(f"HTTP {response.status_code}")
        if response.status_code >= 400:
            raise LLMRejected(f"HTTP {response.status_code}")

        try:
            data = response.json()
            return LLMResponse(
                content=data["choices"][0]["message"]["content"],
                prompt_tokens=data["usage"]["prompt_tokens"],
                completion_tokens=data["usage"]["completion_tokens"],
                model=data.get("model", self._model),
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMUnavailable("unexpected response format") from exc
