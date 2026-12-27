"""Asynchronous, validated adapters for the supported model providers."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, TypeVar
from urllib.parse import quote

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from backend.investigation.contracts import UsageManifest

ResponseT = TypeVar("ResponseT", bound=BaseModel)

PROVIDER_ALIASES = {
    "google": "gemini",
    "google-gemini": "gemini",
    "claude": "anthropic",
    "local": "ollama",
}


class BudgetExceeded(RuntimeError):
    """Raised when local specialist invocations exceed the configured budget."""


class LLMConfigurationError(RuntimeError):
    """Raised when provider configuration is incomplete or invalid."""


class LLMProviderError(RuntimeError):
    """Raised when a provider call fails without exposing provider response data."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class ProviderModelUnavailable(LLMConfigurationError):
    """Raised when the selected model is not available to the configured provider."""


@dataclass(frozen=True)
class LLMResult:
    output: Any
    model_calls: int
    token_estimate: int
    tokens_in: int = 0
    tokens_out: int = 0
    actual_tokens: bool = False
    estimated_cost_usd: float | None = None
    usage_basis: str = "estimated"
    latency_ms: int = 0
    retries: int = 0


def _configured_value(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is not None and value.strip():
        return value.strip()
    return default


class LLMAdapter:
    """Validates provider configuration and returns schema-checked model results."""

    def __init__(
        self,
        mode: str | None = None,
        *,
        provider: str | None = None,
        model: str | None = None,
        max_tool_calls: int = 20,
        max_concurrency: int | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
        request_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        from backend.paths import PROJECT_ROOT

        load_dotenv(PROJECT_ROOT / ".env", override=False)

        selected_mode = (mode or _configured_value("INVESTIGATION_MODE", "replay")).lower()
        if selected_mode not in {"replay", "observed", "live", "ollama"}:
            raise LLMConfigurationError("INVESTIGATION_MODE must be replay, observed, live, or ollama")
        self.mode = selected_mode

        raw_provider = provider or _configured_value(
            "LLM_PROVIDER",
            "ollama" if selected_mode == "ollama" else "gemini",
        )
        self.provider = PROVIDER_ALIASES.get(raw_provider.lower(), raw_provider.lower())
        if self.provider not in {"gemini", "anthropic", "ollama"}:
            raise LLMConfigurationError("LLM_PROVIDER must be gemini, anthropic, or ollama")
        if selected_mode == "ollama" and self.provider != "ollama":
            raise LLMConfigurationError("Ollama mode requires LLM_PROVIDER=ollama")

        default_model = "llama3.2" if self.provider == "ollama" else (
            "gemini-3.6-flash" if self.provider == "gemini" else "claude-sonnet-4-6"
        )
        self.model = model or _configured_value("LLM_MODEL", default_model)
        if not self.model or any(char.isspace() for char in self.model):
            raise LLMConfigurationError("LLM_MODEL must be a non-empty model identifier")

        self.api_key = self._api_key_for(self.provider)
        self.max_tool_calls = max_tool_calls
        try:
            concurrency = int(max_concurrency or _configured_value("SPECIALIST_MAX_CONCURRENCY", "4"))
            configured_timeout = float(
                timeout_seconds or _configured_value("LLM_TIMEOUT_SECONDS", "30")
            )
            retries = int(max_retries if max_retries is not None else _configured_value("LLM_MAX_RETRIES", "2"))
        except ValueError as exc:
            raise LLMConfigurationError("LLM concurrency, timeout, and retry settings must be numeric") from exc
        if concurrency < 1 or configured_timeout <= 0 or retries < 0:
            raise LLMConfigurationError("LLM concurrency and timeout must be positive; retries cannot be negative")
        self.max_concurrency = concurrency
        self.timeout_seconds = configured_timeout
        self.max_retries = retries
        self.request_transport = request_transport
        self.calls = 0
        self._catalog_validated = False
        self._catalog_lock = asyncio.Lock()
        self._semaphore = asyncio.Semaphore(self.max_concurrency)
        self._actual_tokens_in = 0
        self._actual_tokens_out = 0
        self._estimated_tokens_in = 0
        self._estimated_tokens_out = 0
        self._external_calls = 0
        self._successful_model_requests = 0
        self._failed_model_requests = 0
        self._provider_request_attempts = 0
        self._provider_request_successes = 0
        self._provider_request_failures = 0
        self._usage_unavailable_calls = 0
        self._token_usage_unknown = False
        self._retries = 0
        self._total_latency_ms = 0
        self._estimated_cost_usd = 0.0
        self._has_pricing = False
        self._prompt_hasher = hashlib.sha256()

    @staticmethod
    def _api_key_for(provider: str) -> str | None:
        if provider == "gemini":
            return _configured_value("GOOGLE_API_KEY") or _configured_value("GEMINI_API_KEY") or None
        if provider == "anthropic":
            return _configured_value("ANTHROPIC_API_KEY") or None
        return None

    def validate_configuration(self) -> None:
        if self.mode == "live" and self.provider in {"gemini", "anthropic"} and not self.api_key:
            key_name = "GOOGLE_API_KEY or GEMINI_API_KEY" if self.provider == "gemini" else "ANTHROPIC_API_KEY"
            raise LLMConfigurationError(f"{self.provider} live mode requires {key_name}")
        input_rate = _configured_value("LLM_INPUT_USD_PER_MILLION")
        output_rate = _configured_value("LLM_OUTPUT_USD_PER_MILLION")
        pricing_source = _configured_value("LLM_PRICING_SOURCE")
        if bool(input_rate) != bool(output_rate):
            raise LLMConfigurationError("Both live token pricing rates must be configured together")
        if input_rate and not pricing_source:
            raise LLMConfigurationError(
                "LLM_PRICING_SOURCE is required when configuring live pricing rates"
            )
        if input_rate and output_rate:
            try:
                rates = (float(input_rate), float(output_rate))
            except ValueError as exc:
                raise LLMConfigurationError("LLM pricing rates must be numeric USD-per-million values") from exc
            if any(rate < 0 for rate in rates):
                raise LLMConfigurationError("LLM pricing rates cannot be negative")

    async def validate_model_available(self) -> None:
        """Check model visibility before inference; never silently substitutes models."""
        self.validate_configuration()
        if self.mode in {"replay", "observed"} or self._catalog_validated:
            return
        async with self._catalog_lock:
            if self._catalog_validated:
                return
            if self.provider == "gemini":
                await self._validate_gemini_model()
            elif self.provider == "anthropic":
                await self._validate_anthropic_model()
            else:
                await self._validate_ollama_model()
            self._catalog_validated = True

    async def _validate_gemini_model(self) -> None:
        headers = {"x-goog-api-key": self.api_key or ""}
        params: dict[str, str] = {}
        page_count = 0
        while page_count < 20:
            response, _ = await self._request_with_retry(
                "GET",
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers,
                params=params or None,
            )
            if any(
                model.get("name", "").removeprefix("models/") == self.model
                and "generateContent" in model.get("supportedGenerationMethods", [])
                for model in response.get("models", [])
            ):
                return
            token = response.get("nextPageToken")
            if not token:
                break
            params = {"pageToken": str(token)}
            page_count += 1
        raise ProviderModelUnavailable(f"Gemini model {self.model!r} is unavailable to this API key")

    async def _validate_anthropic_model(self) -> None:
        headers = {
            "x-api-key": self.api_key or "",
            "anthropic-version": "2023-06-01",
        }
        params = {"limit": "100"}
        page_count = 0
        try:
            while page_count < 20:
                response, _ = await self._request_with_retry(
                    "GET",
                    "https://api.anthropic.com/v1/models",
                    headers,
                    params=params,
                )
                models = response.get("data", [])
                if any(model.get("id") == self.model for model in models):
                    return
                if not response.get("has_more") or not models:
                    break
                params["after_id"] = str(models[-1].get("id", ""))
                if not params["after_id"]:
                    break
                page_count += 1
        except LLMProviderError as exc:
            raise ProviderModelUnavailable(
                "Could not verify Anthropic model availability; check API key permissions and provider access"
            ) from exc
        raise ProviderModelUnavailable(f"Anthropic model {self.model!r} is unavailable to this API key")

    async def _validate_ollama_model(self) -> None:
        response, _ = await self._request_with_retry(
            "GET",
            f"{self._ollama_base_url()}/api/tags",
            {},
        )
        models = response.get("models", [])
        if not any(
            model.get("name") == self.model
            or model.get("name", "").split(":")[0] == self.model.split(":")[0]
            for model in models
        ):
            raise ProviderModelUnavailable(f"Ollama model {self.model!r} is not available locally")

    async def generate_structured_async(
        self,
        prompt: str,
        response_model: type[ResponseT],
        *,
        system_prompt: str = "",
    ) -> tuple[ResponseT | dict[str, Any], LLMResult]:
        if self.mode == "replay":
            raise LLMConfigurationError(
                "Structured model calls are disabled in replay mode; use deterministic replay fixtures."
            )
        self._reserve_call()
        try:
            await self.validate_model_available()
        except LLMConfigurationError:
            self._failed_model_requests += 1
            raise
        prompt_text = self._format_prompt(prompt, response_model)
        self._prompt_hasher.update(prompt_text.encode("utf-8"))
        started = time.monotonic()
        self._external_calls += 1
        usage_accounted = False
        try:
            async with self._semaphore:
                response, retries = await self._generate_response(prompt_text, system_prompt, response_model)
            latency_ms = round((time.monotonic() - started) * 1000)
            self._total_latency_ms += latency_ms
            parsed, tokens_in, tokens_out, actual_tokens = self._extract_result(response)
            if actual_tokens:
                self._actual_tokens_in += tokens_in
                self._actual_tokens_out += tokens_out
            else:
                tokens_in = max(1, len(prompt_text) // 4)
                tokens_out = max(1, len(json.dumps(parsed, separators=(",", ":"), ensure_ascii=True)) // 4)
                self._estimated_tokens_in += tokens_in
                self._estimated_tokens_out += tokens_out
            usage_accounted = True
            estimated_cost = self._calculate_cost(tokens_in, tokens_out)
            try:
                output = self._validate_output(parsed, response_model)
            except (ValidationError, ValueError, TypeError) as exc:
                raise LLMProviderError(
                    f"{self.provider} returned output that does not match {response_model.__name__}"
                ) from exc
            self._successful_model_requests += 1

            result = LLMResult(
                output=output,
                model_calls=1,
                token_estimate=tokens_in + tokens_out,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                actual_tokens=actual_tokens,
                estimated_cost_usd=estimated_cost,
                usage_basis="actual" if actual_tokens else "estimated",
                latency_ms=latency_ms,
                retries=retries,
            )
            return output, result
        except asyncio.CancelledError:
            self._total_latency_ms += round((time.monotonic() - started) * 1000)
            self._failed_model_requests += 1
            if not usage_accounted:
                self._usage_unavailable_calls += 1
                self._token_usage_unknown = True
            raise
        except (LLMConfigurationError, LLMProviderError, ValidationError, ValueError, TypeError):
            self._total_latency_ms += round((time.monotonic() - started) * 1000)
            self._failed_model_requests += 1
            if not usage_accounted:
                self._usage_unavailable_calls += 1
                self._token_usage_unknown = True
            raise
        except Exception as exc:
            self._total_latency_ms += round((time.monotonic() - started) * 1000)
            self._failed_model_requests += 1
            if not usage_accounted:
                self._usage_unavailable_calls += 1
                self._token_usage_unknown = True
            raise LLMProviderError(f"{self.provider} provider request failed") from exc

    async def _generate_response(
        self,
        prompt: str,
        system_prompt: str,
        response_model: type[BaseModel],
    ) -> tuple[dict[str, Any], int]:
        if self.provider == "gemini":
            return await self._generate_gemini(prompt, system_prompt)
        if self.provider == "anthropic":
            return await self._generate_anthropic(prompt, system_prompt)
        return await self._generate_ollama(prompt, system_prompt, response_model)

    async def _generate_gemini(self, prompt: str, system_prompt: str) -> tuple[dict[str, Any], int]:
        model_path = quote(self.model, safe="-.")
        headers = {"x-goog-api-key": self.api_key or ""}
        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        response, retries = await self._request_with_retry(
            "POST",
            f"https://generativelanguage.googleapis.com/v1beta/models/{model_path}:generateContent",
            headers,
            json_body=body,
            count_usage=True,
        )
        candidates = response.get("candidates", [])
        if not candidates or candidates[0].get("finishReason") == "SAFETY":
            raise LLMProviderError("Gemini did not return a usable response")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts)
        usage = response.get("usageMetadata", {})
        return {
            "text": text,
            "usage": {
                "input": usage.get("promptTokenCount"),
                "output": usage.get("candidatesTokenCount"),
            },
        }, retries

    async def _generate_anthropic(self, prompt: str, system_prompt: str) -> tuple[dict[str, Any], int]:
        headers = {
            "x-api-key": self.api_key or "",
            "anthropic-version": "2023-06-01",
        }
        body = {
            "model": self.model,
            "max_tokens": 4096,
            "temperature": 0,
            "system": system_prompt or "Return only valid JSON matching the requested schema.",
            "messages": [{"role": "user", "content": prompt}],
        }
        response, retries = await self._request_with_retry(
            "POST",
            "https://api.anthropic.com/v1/messages",
            headers,
            json_body=body,
            count_usage=True,
        )
        text = "".join(
            block.get("text", "")
            for block in response.get("content", [])
            if block.get("type") == "text"
        )
        usage = response.get("usage", {})
        return {
            "text": text,
            "usage": {
                "input": usage.get("input_tokens"),
                "output": usage.get("output_tokens"),
            },
        }, retries

    async def _generate_ollama(
        self,
        prompt: str,
        system_prompt: str,
        response_model: type[BaseModel],
    ) -> tuple[dict[str, Any], int]:
        body = {
            "model": self.model,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "format": response_model.model_json_schema(mode="validation"),
            "options": {"temperature": 0},
        }
        response, retries = await self._request_with_retry(
            "POST",
            f"{self._ollama_base_url()}/api/generate",
            {},
            json_body=body,
            count_usage=True,
        )
        return {
            "text": response.get("response", ""),
            "usage": {
                "input": response.get("prompt_eval_count"),
                "output": response.get("eval_count"),
            },
        }, retries

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        count_usage: bool = False,
    ) -> tuple[dict[str, Any], int]:
        retries = 0
        while True:
            try:
                response = await self._request_json(
                    method,
                    url,
                    headers,
                    params=params,
                    json_body=json_body,
                    count_usage=count_usage,
                )
                self._retries += retries
                return response, retries
            except LLMProviderError as exc:
                if not getattr(exc, "retryable", False) or retries >= self.max_retries:
                    raise
                retries += 1
                self._retries += 1
                await asyncio.sleep(min(0.25 * (2 ** (retries - 1)), 2))

    async def _request_json(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        count_usage: bool = False,
    ) -> dict[str, Any]:
        if count_usage:
            self._provider_request_attempts += 1
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self.request_transport,
            ) as client:
                response = await client.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=json_body,
                )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            if count_usage:
                self._provider_request_failures += 1
            raise LLMProviderError(
                f"{self.provider} provider request failed due to a network error",
                retryable=True,
            ) from exc
        except asyncio.CancelledError:
            if count_usage:
                self._provider_request_failures += 1
            raise

        if response.status_code == 429 or response.status_code >= 500:
            if count_usage:
                self._provider_request_failures += 1
            raise LLMProviderError(
                f"{self.provider} provider is temporarily unavailable",
                retryable=True,
            )
        if response.status_code >= 400:
            if count_usage:
                self._provider_request_failures += 1
            if response.status_code in {401, 403}:
                raise LLMConfigurationError(f"{self.provider} authentication or permissions check failed")
            raise LLMProviderError(f"{self.provider} provider request failed with HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError as exc:
            if count_usage:
                self._provider_request_failures += 1
            raise LLMProviderError(f"{self.provider} returned malformed JSON") from exc
        if not isinstance(payload, dict):
            if count_usage:
                self._provider_request_failures += 1
            raise LLMProviderError(f"{self.provider} returned an invalid response shape")
        if count_usage:
            self._provider_request_successes += 1
        return payload

    @staticmethod
    def _extract_result(response: dict[str, Any]) -> tuple[Any, int, int, bool]:
        content = response.get("text", "")
        try:
            parsed = json.loads(content)
        except (TypeError, json.JSONDecodeError) as exc:
            raise LLMProviderError("Model response was not valid JSON") from exc
        if not isinstance(parsed, dict):
            raise LLMProviderError("Model response must be a JSON object")
        usage = response.get("usage", {})
        input_count = usage.get("input")
        output_count = usage.get("output")
        actual = isinstance(input_count, int) and isinstance(output_count, int)
        return parsed, input_count or 0, output_count or 0, actual

    @staticmethod
    def _validate_output(payload: Any, response_model: type[ResponseT]) -> ResponseT:
        if isinstance(payload, response_model):
            return payload
        return response_model.model_validate(payload)

    @staticmethod
    def _format_prompt(prompt: str, response_model: type[BaseModel]) -> str:
        schema = json.dumps(response_model.model_json_schema(mode="validation"), sort_keys=True)
        return (
            f"{prompt}\n\nReturn one JSON object that strictly matches this schema:\n{schema}"
            "\nDo not include markdown, unverified facts, or unsupported evidence identifiers."
        )

    def _calculate_cost(self, tokens_in: int, tokens_out: int) -> float | None:
        input_rate = _configured_value("LLM_INPUT_USD_PER_MILLION")
        output_rate = _configured_value("LLM_OUTPUT_USD_PER_MILLION")
        if not input_rate or not output_rate:
            return None
        try:
            rate_in, rate_out = float(input_rate), float(output_rate)
        except ValueError as exc:
            raise LLMConfigurationError("LLM pricing rates must be numeric USD-per-million values") from exc
        if rate_in < 0 or rate_out < 0:
            raise LLMConfigurationError("LLM pricing rates cannot be negative")
        self._has_pricing = True
        cost = (tokens_in * rate_in + tokens_out * rate_out) / 1_000_000
        self._estimated_cost_usd += cost
        return cost

    def usage_manifest(self) -> UsageManifest:
        if self.mode in {"replay", "observed"}:
            provider, model = ("replay", "not_called") if self.mode == "replay" else ("local", "evidence-correlator-v1")
            tokens_in = tokens_out = self._external_calls = 0
            cost, usage_basis, cost_basis = 0.0, "replay" if self.mode == "replay" else "actual", "none"
        elif not self._external_calls:
            provider, model = self.provider, self.model
            tokens_in = tokens_out = 0
            cost, usage_basis, cost_basis = 0.0, "actual", "none"
        else:
            provider, model = self.provider, self.model
            tokens_in = None if self._token_usage_unknown else self._actual_tokens_in + self._estimated_tokens_in
            tokens_out = None if self._token_usage_unknown else self._actual_tokens_out + self._estimated_tokens_out
            cost = self._estimated_cost_usd if self._has_pricing and not self._token_usage_unknown else None
            usage_basis = (
                "unavailable" if self._token_usage_unknown
                else "actual" if self._external_calls and not self._estimated_tokens_in
                else "estimated" if self._external_calls
                else "unavailable"
            )
            cost_basis = (
                "estimated" if self._has_pricing and not self._usage_unavailable_calls
                else "unavailable"
            )
            if self._token_usage_unknown:
                cost = None
        return UsageManifest(
            exact_mode=self.mode,
            model_version=model,
            prompt_sha256=self._prompt_hasher.hexdigest(),
            provider=provider,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cached_tokens=0,
            tool_calls=self.calls,
            external_model_calls=self._external_calls,
            attempted_model_requests=self._external_calls,
            successful_model_requests=self._successful_model_requests,
            failed_model_requests=self._failed_model_requests,
            attempted_provider_requests=self._provider_request_attempts,
            successful_provider_responses=self._provider_request_successes,
            failed_provider_requests=self._provider_request_failures,
            retry_count=self._retries,
            latency_ms=self._total_latency_ms,
            estimated_cost_usd=cost,
            usage_basis=usage_basis,
            pricing_source=_configured_value("LLM_PRICING_SOURCE") or None,
            cost_basis=cost_basis,
        )

    def _reserve_call(self) -> None:
        if self.calls >= self.max_tool_calls:
            raise BudgetExceeded(
                f"Model call budget exceeded ({self.max_tool_calls}); reduce fan-out or raise the configured budget"
            )
        self.calls += 1

    @staticmethod
    def _ollama_base_url() -> str:
        return _configured_value("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")

    def generate(self, prompt: str, call_key: str | None = None) -> LLMResult:
        """Backward-compatible synchronous helper for existing unit-level integrations."""
        if call_key:
            prompt = f"Invocation key: {call_key}\n{prompt}"
        if self.mode == "replay":
            self._reserve_call()
            return LLMResult(
                output={"claims": [], "confidence": 0.0, "missing_evidence_hints": []},
                model_calls=0,
                token_estimate=0,
                usage_basis="replay",
            )
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("Use generate_structured_async() from asynchronous investigation code")

        class OutputEnvelope(BaseModel):
            result: Any

        output, result = asyncio.run(
            self.generate_structured_async(
                prompt,
                OutputEnvelope,
                system_prompt="Return a JSON object in the result field.",
            )
        )
        return LLMResult(
            output=output.result,
            model_calls=result.model_calls,
            token_estimate=result.token_estimate,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            actual_tokens=result.actual_tokens,
            estimated_cost_usd=result.estimated_cost_usd,
            usage_basis=result.usage_basis,
            latency_ms=result.latency_ms,
            retries=result.retries,
        )
