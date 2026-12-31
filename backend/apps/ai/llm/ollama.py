import logging
import time

import httpx

from .base import (
    LLMClient,
    LLMInvalidOutput,
    LLMRejected,
    LLMRequest,
    LLMResponse,
    LLMTimeout,
    LLMUnavailable,
)

logger = logging.getLogger(__name__)

TEMPERATURE = 0.2


class LocalModelTimeout(LLMTimeout):
    """A local model that ran out of time will run out again on the same
    machine: unlike a busy online provider, retrying only doubles the wait."""

    retryable = False


class OllamaClient(LLMClient):
    """Local model served by Ollama: no API key, course content stays on our machine."""

    def __init__(self, *, url, model, num_ctx, timeout, transport=None):
        self.url = url.rstrip("/") + "/api/chat"
        self.model = model
        self.num_ctx = num_ctx
        self.timeout = timeout
        self.transport = transport

    def complete(self, request: LLMRequest) -> LLMResponse:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
            "stream": False,
            "options": {
                "temperature": TEMPERATURE,
                "num_predict": request.max_output_tokens,
                # Ollama's default context is small and silently truncates long prompts.
                "num_ctx": self.num_ctx,
            },
        }
        if request.json_mode:
            payload["format"] = "json"

        started = time.monotonic()
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(self.url, json=payload)
        except httpx.TimeoutException as exc:
            raise LocalModelTimeout("ollama timeout") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailable("ollama unreachable") from exc

        # Never log the prompt or the answer: they contain the student's course.
        logger.info(
            "ollama call status=%s duration=%.1fs model=%s",
            response.status_code,
            time.monotonic() - started,
            self.model,
        )

        if response.status_code >= 500:
            raise LLMUnavailable(f"HTTP {response.status_code}")
        if response.status_code >= 400:
            # 404 = model not pulled: a config error, retrying won't help.
            raise LLMRejected(f"HTTP {response.status_code}")

        try:
            data = response.json()
            content = data["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise LLMInvalidOutput("unexpected ollama response") from exc

        if data.get("done_reason") == "length":
            # num_predict reached: the JSON is cut, no point parsing it.
            raise LLMInvalidOutput("output truncated")

        return LLMResponse(
            content=content,
            prompt_tokens=data.get("prompt_eval_count", 0),
            completion_tokens=data.get("eval_count", 0),
            model=data.get("model", self.model),
        )
