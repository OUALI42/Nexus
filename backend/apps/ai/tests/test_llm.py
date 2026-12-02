import json

import httpx
import pytest
from django.core.exceptions import ImproperlyConfigured

from apps.ai.llm import (
    FakeLLMClient,
    LLMRateLimited,
    LLMRejected,
    LLMRequest,
    LLMTimeout,
    LLMUnavailable,
    complete_with_retry,
    get_llm_client,
)
from apps.ai.llm import retry as retry_module
from apps.ai.llm.mistral import MistralClient

API_KEY = "test-secret-key"
REQUEST = LLMRequest(system="Consignes", user="Cours", max_output_tokens=50)


def mistral(handler) -> MistralClient:
    return MistralClient(
        api_key=API_KEY,
        model="mistral-test",
        url="https://api.mistral.test/v1/chat/completions",
        timeout=5,
        transport=httpx.MockTransport(handler),
    )


def ok_response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "model": "mistral-test",
            "choices": [{"message": {"content": '{"ok": true}'}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 4},
        },
    )


# --- Mistral client --------------------------------------------------------


def test_mistral_sends_the_expected_request_and_reads_the_answer():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["auth"] = request.headers["Authorization"]
        sent["body"] = json.loads(request.content)
        return ok_response(request)

    response = mistral(handler).complete(REQUEST)

    assert sent["auth"] == f"Bearer {API_KEY}"
    assert sent["body"]["messages"] == [
        {"role": "system", "content": "Consignes"},
        {"role": "user", "content": "Cours"},
    ]
    assert sent["body"]["max_tokens"] == 50
    assert sent["body"]["response_format"] == {"type": "json_object"}
    assert response.content == '{"ok": true}'
    assert (response.prompt_tokens, response.completion_tokens) == (12, 4)


@pytest.mark.parametrize(
    ("status", "error_class"),
    [
        (429, LLMRateLimited),
        (500, LLMUnavailable),
        (503, LLMUnavailable),
        (401, LLMRejected),
    ],
)
def test_http_errors_become_typed_errors(status, error_class):
    client = mistral(lambda request: httpx.Response(status, json={"message": API_KEY}))

    with pytest.raises(error_class) as error:
        client.complete(REQUEST)

    # Even if the provider echoes the key back, it never reaches our errors.
    assert API_KEY not in str(error.value)
    assert API_KEY not in error.value.message


def test_a_rate_limit_keeps_the_retry_after_delay():
    client = mistral(lambda request: httpx.Response(429, headers={"Retry-After": "3"}))

    with pytest.raises(LLMRateLimited) as error:
        client.complete(REQUEST)

    assert error.value.retry_after == 3


def test_a_timeout_becomes_llm_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    with pytest.raises(LLMTimeout):
        mistral(handler).complete(REQUEST)


def test_an_unexpected_answer_format_is_an_error():
    client = mistral(lambda request: httpx.Response(200, json={"unexpected": True}))

    with pytest.raises(LLMUnavailable):
        client.complete(REQUEST)


# --- Retries ---------------------------------------------------------------


@pytest.fixture
def no_sleep(monkeypatch):
    delays = []
    monkeypatch.setattr(retry_module.time, "sleep", delays.append)
    return delays


def test_temporary_errors_are_retried_then_succeed(no_sleep):
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(503) if len(attempts) < 3 else ok_response(request)

    response = complete_with_retry(mistral(handler), REQUEST)

    assert response.content == '{"ok": true}'
    assert len(attempts) == 3
    assert len(no_sleep) == 2


def test_a_refused_request_is_not_retried(no_sleep):
    client = FakeLLMClient(error=LLMRejected("HTTP 400"))

    with pytest.raises(LLMRejected):
        complete_with_retry(client, REQUEST)

    assert len(client.requests) == 1
    assert no_sleep == []


def test_retries_stop_after_the_last_attempt(no_sleep):
    client = FakeLLMClient(error=LLMUnavailable("HTTP 503"))

    with pytest.raises(LLMUnavailable):
        complete_with_retry(client, REQUEST)

    assert len(client.requests) == retry_module.MAX_ATTEMPTS


# --- Provider selection ----------------------------------------------------


def test_tests_always_use_the_fake_client():
    assert isinstance(get_llm_client(), FakeLLMClient)


def test_mistral_without_a_key_is_a_configuration_error(settings):
    settings.LLM_PROVIDER = "mistral"
    settings.MISTRAL_API_KEY = ""

    with pytest.raises(ImproperlyConfigured):
        get_llm_client()
