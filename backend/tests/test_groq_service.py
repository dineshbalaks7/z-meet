"""Exercise the installed LangChain/Groq serialization against an offline SDK stub."""

import asyncio
import json

import httpx
import pytest
from groq import AuthenticationError, BadRequestError, RateLimitError

from app.core.config import Settings
from app.llm.groq_service import GroqService, LLMOutputLimitError, LLMServiceError
from app.schemas.meeting_intelligence import QualityReview


class CompletionStub:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.requests = []

    async def create(self, **kwargs):
        self.requests.append(kwargs)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        if response is None:
            await asyncio.Event().wait()
        content, finish = response if isinstance(response, tuple) else (response, "stop")
        return {
            "id": "offline-completion", "object": "chat.completion", "created": 0,
            "model": "openai/gpt-oss-20b",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }


def provider_error(kind, status, message, headers=None):
    response = httpx.Response(status, request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"), headers=headers)
    return kind(message, response=response, body={"error": {"message": message}})


def service(stub, **kwargs):
    kwargs.setdefault("intelligence_call_cache_enabled", False)
    config = Settings(_env_file=None, groq_api_key="offline-test-value", **kwargs)
    adapter = GroqService(config)
    adapter.client.async_client = stub
    return adapter


def test_native_structured_output_installed_sdk_and_usage():
    stub = CompletionStub(json.dumps({"findings": []}))
    adapter = service(stub)
    result = asyncio.run(adapter.generate(QualityReview, "Audit the DATA", {"items": {}}))
    assert result == QualityReview()
    request = stub.requests[0]
    response_format = request["response_format"]
    assert response_format["type"] == "json_schema" and response_format["json_schema"]["strict"]
    schema = response_format["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == set(schema["required"])
    assert adapter.metrics.input_tokens == 10 and adapter.metrics.output_tokens == 5
    assert adapter.metrics.llm_calls == 1 and adapter.metrics.llm_duration_seconds > 0


def test_native_unsupported_falls_back_to_validated_json():
    stub = CompletionStub(
        provider_error(BadRequestError, 400, "json_schema response_format is not supported"),
        '{"findings": []}',
    )
    adapter = service(stub)
    asyncio.run(adapter.generate(QualityReview, "Audit", {}))
    assert len(stub.requests) == 2
    assert stub.requests[-1]["response_format"] == {"type": "json_object"}
    assert "schema" in stub.requests[-1]["messages"][0]["content"]


def test_invalid_fallback_json_retries_within_same_budget(monkeypatch):
    stub = CompletionStub(
        provider_error(BadRequestError, 400, "json_schema is unsupported"),
        "not json", '{"findings": []}',
    )
    adapter = service(stub, llm_max_retries=1)
    asyncio.run(adapter.generate(QualityReview, "Audit", {}))
    assert len(stub.requests) == 3
    assert adapter.metrics.retries == 2  # Format fallback plus one schema retry.


def test_rate_limit_retry_honors_retry_after(monkeypatch):
    delays = []
    async def no_wait(delay):
        delays.append(delay)
    monkeypatch.setattr("app.llm.groq_service.asyncio.sleep", no_wait)
    stub = CompletionStub(provider_error(RateLimitError, 429, "private-provider-response", {"retry-after": "3"}), '{"findings": []}')
    adapter = service(stub, llm_max_retries=1)
    asyncio.run(adapter.generate(QualityReview, "Audit", {}))
    assert delays == [3] and adapter.metrics.retries == 1
    assert stub.requests[1]["response_format"]["type"] == "json_schema"


def test_rate_limit_delay_in_groq_message_without_header():
    error = provider_error(RateLimitError, 429, "Token limit. Please try again in 25.5s.")
    assert GroqService.retry_delay(error, 0) == 26
    error = provider_error(RateLimitError, 429, "Please try again in 1m2.5s.")
    assert GroqService.retry_delay(error, 0) == 63


def test_auth_failure_is_sanitized_without_fallback_or_retry():
    stub = CompletionStub(provider_error(AuthenticationError, 401, "private-key-and-transcript"))
    adapter = service(stub)
    with pytest.raises(LLMServiceError) as error:
        asyncio.run(adapter.generate(QualityReview, "Audit", {}))
    assert "private" not in str(error.value) and len(stub.requests) == 1


def test_timeout_is_bounded_and_sanitized():
    stub = CompletionStub(None)
    adapter = service(stub, llm_timeout=0.01, llm_max_retries=0)
    with pytest.raises(LLMServiceError, match="timed out"):
        asyncio.run(adapter.generate(QualityReview, "Audit", {}))
    assert len(stub.requests) == 1


def test_truncated_valid_json_is_reported_without_replaying_same_request():
    stub = CompletionStub(('{"findings": []}', "length"), '{"findings": []}')
    adapter = service(stub, llm_max_retries=1)
    with pytest.raises(LLMOutputLimitError, match="output limit"):
        asyncio.run(adapter.generate(QualityReview, "Audit", {}))
    assert len(stub.requests) == 1 and adapter.metrics.input_tokens == 10


def test_oversized_input_is_rejected_before_network():
    stub = CompletionStub()
    adapter = service(stub)
    with pytest.raises(LLMServiceError, match="token budget"):
        asyncio.run(adapter.generate(QualityReview, "Audit", {"data": "x" * 150000}))
    assert stub.requests == []
