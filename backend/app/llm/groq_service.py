"""Central hosted Groq adapter with validated outputs and bounded async retries."""

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import perf_counter
from typing import TypeVar

from groq import APIConnectionError, APIStatusError, APITimeoutError, BadRequestError, RateLimitError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.schemas.meeting_intelligence import ProcessingMetrics
from app.llm.token_budget import compact_schema, count_tokens, json_text
from app.llm.evidence_references import INSTRUCTIONS, REPORT_SCHEMAS, prepare_evidence_references, reference_schema, restore_evidence_references
from app.llm.report_call_cache import cache_path, load_cached, save_cached

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)


class LLMServiceError(RuntimeError):
    """Safe public error: contains no provider response, prompt or credential."""


class LLMOutputLimitError(LLMServiceError):
    pass


class LLMInputBudgetError(LLMServiceError):
    pass


class GroqService:
    def __init__(self, settings: Settings):
        if not settings.groq_api_key or not settings.groq_api_key.get_secret_value().strip():
            raise LLMServiceError("GROQ_API_KEY is not configured")
        if not settings.groq_model.strip():
            raise LLMServiceError("GROQ_MODEL is not configured")
        self.settings = settings
        self.metrics = ProcessingMetrics(model=settings.groq_model, token_accounting="local_tokenizer_with_utf8_fallback")
        self.client = ChatGroq(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            temperature=settings.llm_temperature,
            timeout=settings.llm_timeout,
            max_retries=0,  # One retry budget, owned here rather than multiplied by SDK retries.
            max_tokens=settings.llm_max_output_tokens,
            **({"reasoning_effort": settings.llm_reasoning_effort} if settings.llm_reasoning_effort else {}),
        )
        self._semaphore = asyncio.Semaphore(settings.intelligence_concurrency)
        self._native = settings.groq_model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b")
        self.allow_format_fallback = True
        self._request_rejection = None
        self.stop_queued_on_rejection = True

    def _account(self, message) -> None:
        usage = getattr(message, "usage_metadata", None)
        if usage:
            self.metrics.input_tokens += usage.get("input_tokens", 0)
            self.metrics.output_tokens += usage.get("output_tokens", 0)
        else:
            self.metrics.usage_complete = False

    @staticmethod
    def retry_delay(error: RateLimitError, attempt: int) -> float:
        headers = error.response.headers
        value = headers.get("retry-after")
        if value:
            try:
                return max(0, float(value))
            except ValueError:
                try:
                    return max(0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
                except (TypeError, ValueError):
                    pass
        milliseconds = headers.get("retry-after-ms")
        if milliseconds:
            try:
                return max(0, float(milliseconds) / 1000)
            except ValueError:
                pass
        # Some Groq token-limit responses put the wait only in their error message.
        # Parse the duration without logging or persisting the provider body.
        body = error.body if isinstance(error.body, dict) else {}
        detail = body.get("error", body)
        message = detail.get("message", "") if isinstance(detail, dict) else ""
        match = re.search(r"try again in\s+(?:(\d+(?:\.\d+)?)m)?\s*(?:(\d+(?:\.\d+)?)s)?", str(message), re.IGNORECASE)
        if match and any(match.groups()):
            return float(match.group(1) or 0) * 60 + float(match.group(2) or 0) + 0.5
        return min(10 * 2 ** attempt, 60)

    def payload_budget(self, schema, system):
        ceiling = min(self.settings.llm_context_tokens, self.settings.llm_request_token_limit)
        if schema.__name__ in REPORT_SCHEMAS:
            provider_schema = reference_schema(schema, ["E1"])
            system += INSTRUCTIONS
            reference_margin = 128
        else:
            provider_schema = compact_schema(schema)
            reference_margin = 0
        overhead = count_tokens(system) + count_tokens(json_text(provider_schema)) + 256 + reference_margin
        return ceiling - self.settings.llm_max_output_tokens - overhead

    @staticmethod
    def payload_size(schema, payload):
        _, provider_payload, _, _ = prepare_evidence_references(schema, payload)
        return count_tokens(json_text(provider_payload))

    @staticmethod
    def rejection_details(error):
        body = error.body if isinstance(error.body, dict) else {}
        detail = body.get("error", body)
        detail = detail if isinstance(detail, dict) else {}
        raw_code = str(detail.get("code") or detail.get("type") or "unknown")
        codes = {"invalid_request_error", "invalid_json_schema", "json_validate_failed", "schema_validation_failed", "model_not_found", "model_decommissioned", "unsupported_parameter", "invalid_api_key", "invalid_value", "bad_request"}
        code = raw_code if raw_code in codes else "unknown"
        raw_param = str(detail.get("param") or "").split(".")[0]
        parameters = {"response_format", "reasoning_effort", "model", "messages", "max_tokens", "max_completion_tokens", "temperature", "stream", "tools"}
        param = raw_param if raw_param in parameters else "unknown"
        # Inspect provider text only for known categories. Never expose the raw
        # error message or failed_generation, which may contain meeting content.
        message = str(detail.get("message") or "").lower()
        if param == "unknown":
            param = next((name for name in sorted(parameters) if re.search(r"\b" + name + r"\b", message)), "unknown")
        schema_error = param == "response_format" or code in {"invalid_json_schema", "json_validate_failed", "schema_validation_failed"} or any(word in message for word in ("json_schema", "json schema", "response_format", "invalid schema", "unsupported schema", "additionalproperties", "minlength", "schema_validation"))
        category = "schema" if schema_error else param if param != "unknown" else "request"
        return code, param, category

    @classmethod
    def rejected_request(cls, error, schema):
        code, param, category = cls.rejection_details(error)
        logger.warning("Groq request rejected schema=%s code=%s parameter=%s category=%s", schema.__name__, code, param, category)
        return LLMServiceError(f"Groq rejected the {category} configuration (code={code}, parameter={param}). The same 400 request was not retried.")

    async def generate(self, schema: type[T], system: str, payload: dict) -> T:
        path = cache_path(self.settings, schema, system, payload)
        cached = load_cached(path, schema)
        if cached is not None:
            self.metrics.llm_cache_hits += 1
            return cached
        provider_schema, provider_payload, sources, instructions = prepare_evidence_references(schema, payload)
        system += instructions
        payload_text = json_text(provider_payload)
        ceiling = min(self.settings.llm_context_tokens, self.settings.llm_request_token_limit)
        total = count_tokens(system) + count_tokens(json_text(provider_schema)) + count_tokens(payload_text) + self.settings.llm_max_output_tokens + 256
        if total > ceiling:
            raise LLMInputBudgetError("Groq request exceeds the configured account token budget before submission; reduce chunk/output sizes or adjust LLM_REQUEST_TOKEN_LIMIT to your account limit")
        messages = [
            SystemMessage(content=system),
            HumanMessage(content=payload_text),
        ]
        async with self._semaphore:
            if self.stop_queued_on_rejection and self._request_rejection is not None:
                raise LLMServiceError(str(self._request_rejection))
            cached = load_cached(path, schema)
            if cached is not None:
                self.metrics.llm_cache_hits += 1
                return cached
            started = perf_counter()
            try:
                # Native fallback is a separate format negotiation, never triggered by auth/429.
                for attempt in range(self.settings.llm_max_retries + 1):
                    try:
                        result = await self._invoke(schema, messages, provider_schema, sources)
                        try:
                            save_cached(path, result)
                        except OSError:
                            logger.warning("Unable to cache completed report step schema=%s", schema.__name__)
                        return result
                    except LLMOutputLimitError as exc:
                        if self.stop_queued_on_rejection:
                            self._request_rejection = exc
                        raise
                    except BadRequestError as exc:
                        # Invalid requests do not improve by replaying identical
                        # messages. A schema-only fallback, if allowed, is owned
                        # by _invoke and runs at most once.
                        rejection = self.rejected_request(exc, schema)
                        if self.stop_queued_on_rejection:
                            self._request_rejection = rejection
                        raise rejection from None
                    except (ValidationError, json.JSONDecodeError, ValueError):
                        if attempt >= self.settings.llm_max_retries:
                            raise LLMServiceError("Groq output did not pass schema validation") from None
                    except (RateLimitError, APIConnectionError, APITimeoutError, asyncio.TimeoutError) as exc:
                        if attempt >= self.settings.llm_max_retries:
                            message = "Groq rate limit reached; wait and submit again" if isinstance(exc, RateLimitError) else "Groq request timed out or connection failed; retry later"
                            raise LLMServiceError(message) from None
                        delay = min(2 ** attempt, 30)
                        if isinstance(exc, RateLimitError):
                            delay = self.retry_delay(exc, attempt)
                            if delay > 120:
                                raise LLMServiceError("Groq rate limit requires a later retry") from None
                        await asyncio.sleep(delay)
                    except APIStatusError as exc:
                        if exc.status_code == 413:
                            raise LLMServiceError("Groq rejected this request's token size. Set LLM_REQUEST_TOKEN_LIMIT to the account limit and reduce chunk/output sizes; the oversized request was not retried") from None
                        if exc.status_code < 500 or attempt >= self.settings.llm_max_retries:
                            raise LLMServiceError("Groq service request failed") from None
                        await asyncio.sleep(min(2 ** attempt, 30))
                    self.metrics.retries += 1
            finally:
                self.metrics.llm_duration_seconds += perf_counter() - started
        raise LLMServiceError("Groq generation exhausted its retry budget")

    async def _invoke(self, schema: type[T], messages: list, provider_schema=None, sources=None) -> T:
        provider_schema = provider_schema if provider_schema is not None else compact_schema(schema)
        self.metrics.llm_calls += 1
        if self._native:
            runnable = self.client.bind(response_format={"type": "json_schema", "json_schema": {
                "name": schema.__name__, "strict": True, "schema": provider_schema,
            }})
            try:
                message = await asyncio.wait_for(runnable.ainvoke(messages), self.settings.llm_timeout)
            except BadRequestError as exc:
                code, param, category = self.rejection_details(exc)
                if self.allow_format_fallback and category == "schema":
                    logger.warning("Groq native schema rejected schema=%s code=%s parameter=%s; attempting one JSON-object fallback", schema.__name__, code, param)
                    self._native = False
                    self.metrics.retries += 1
                    return await self._invoke(schema, messages, provider_schema, sources)
                raise
            return self._parse_response(schema, message, sources)
        fallback_messages = [SystemMessage(content=messages[0].content + "\nReturn JSON matching this schema:\n" + json_text(provider_schema)), *messages[1:]]
        message = await asyncio.wait_for(
            self.client.bind(response_format={"type": "json_object"}).ainvoke(fallback_messages),
            self.settings.llm_timeout,
        )
        return self._parse_response(schema, message, sources)

    def _parse_response(self, schema, message, sources):
        self._account(message)
        finish = message.response_metadata.get("finish_reason")
        usage = getattr(message, "usage_metadata", None) or {}
        logger.info("Groq completion schema=%s finish_reason=%s input_tokens=%s output_tokens=%s", schema.__name__, finish if finish in ("stop", "length", "tool_calls") else "unknown", usage.get("input_tokens", 0), usage.get("output_tokens", 0))
        if message.response_metadata.get("finish_reason") == "length":
            raise LLMOutputLimitError("Groq reached the response output limit; reduce source size or increase the output allowance within your account token budget")
        parsed = json.loads(message.content)
        if sources:
            parsed = restore_evidence_references(parsed, sources)
        return schema.model_validate(parsed)
