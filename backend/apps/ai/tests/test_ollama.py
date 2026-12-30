import json

import httpx
import pytest

from apps.ai.llm import get_llm_client
from apps.ai.llm.base import (
    LLMInvalidOutput,
    LLMRejected,
    LLMRequest,
    LLMTimeout,
    LLMUnavailable,
)
from apps.ai.llm.ollama import OllamaClient

URL = "http://ollama.test:11434"
REQUEST = LLMRequest(system="system prompt", user="course", max_output_tokens=100)


def make_client(handler):
    return OllamaClient(
        url=URL,
        model="qwen2.5:3b",
        num_ctx=8192,
        timeout=5,
        transport=httpx.MockTransport(handler),
    )


def ok_body(**overrides):
    body = {
        "model": "qwen2.5:3b",
        "message": {"role": "assistant", "content": '{"title": "Suites"}'},
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": 42,
        "eval_count": 7,
    }
    body.update(overrides)
    return body


def test_sends_chat_payload_with_json_format_and_context_size():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=ok_body())

    make_client(handler).complete(REQUEST)

    body = seen["body"]
    assert seen["url"] == f"{URL}/api/chat"
    assert body["stream"] is False
    assert body["format"] == "json"
    assert body["messages"] == [
        {"role": "system", "content": "system prompt"},
        {"role": "user", "content": "course"},
    ]
    assert body["options"]["num_predict"] == 100
    assert body["options"]["num_ctx"] == 8192


def test_returns_content_and_token_counts():
    response = make_client(
        lambda request: httpx.Response(200, json=ok_body())
    ).complete(REQUEST)

    assert response.content == '{"title": "Suites"}'
    assert response.prompt_tokens == 42
    assert response.completion_tokens == 7
    assert response.model == "qwen2.5:3b"


def test_truncated_output_is_invalid():
    client = make_client(
        lambda request: httpx.Response(200, json=ok_body(done_reason="length"))
    )

    with pytest.raises(LLMInvalidOutput):
        client.complete(REQUEST)


def test_unexpected_body_is_invalid():
    client = make_client(lambda request: httpx.Response(200, json={"oops": True}))

    with pytest.raises(LLMInvalidOutput):
        client.complete(REQUEST)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (404, LLMRejected),
        (400, LLMRejected),
        (500, LLMUnavailable),
        (503, LLMUnavailable),
    ],
)
def test_http_errors_are_mapped(status, error):
    client = make_client(
        lambda request: httpx.Response(status, json={"error": "model not found"})
    )

    with pytest.raises(error):
        client.complete(REQUEST)


def test_ollama_stopped_is_unavailable_and_retryable():
    def handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(LLMUnavailable) as exc_info:
        make_client(handler).complete(REQUEST)

    assert exc_info.value.retryable is True


def test_slow_model_raises_timeout():
    def handler(request):
        raise httpx.ReadTimeout("too slow", request=request)

    with pytest.raises(LLMTimeout) as exc_info:
        make_client(handler).complete(REQUEST)

    # Retrying would only double the wait on the same CPU.
    assert exc_info.value.retryable is False


def test_factory_builds_ollama_client(settings):
    settings.LLM_PROVIDER = "ollama"
    settings.OLLAMA_MODEL = "qwen2.5:3b"

    client = get_llm_client()

    assert isinstance(client, OllamaClient)
    assert client.model == "qwen2.5:3b"
