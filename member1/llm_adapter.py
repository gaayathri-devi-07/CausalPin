from __future__ import annotations

import json
import os
import random
import time
import urllib.request
from typing import Any

from .contracts import UsageManifest
from .prompts import prompt_sha256


MODEL_COSTS = {
    "gemini-3.6-flash": 0.0000001,
    "gemini-3.8-flash": 0.0000001,
}


class BudgetExceeded(RuntimeError):
    pass


class LLMAdapter:
    def __init__(self, mode: str | None = None) -> None:
        self.mode = mode or os.getenv("MODE", "replay").lower()
        self.provider = os.getenv("LLM_PROVIDER", "gemini").lower()
        self.model = os.getenv("LLM_MODEL", "gemini-3.6-flash")
        self.max_tokens = int(os.getenv("MAX_TOKENS_PER_RUN", "25000"))
        self.max_tool_calls = int(os.getenv("MAX_TOOL_CALLS", "12"))
        self.seed = int(os.getenv("LLM_SEED", "42"))
        self.temperature = 0.0
        self.tokens_in = 0
        self.tokens_out = 0
        self.tool_calls = 0
        self.manifests: list[UsageManifest] = []

    def _cost(self) -> float:
        if self.mode == "live" and self.model not in MODEL_COSTS:
            raise BudgetExceeded("Live provider model has no explicit cost table entry")
        return MODEL_COSTS.get(self.model, 0.0)

    def generate(self, prompt: str, task_signature: str = "", tokens_saved: int = 0) -> dict[str, Any]:
        sha = prompt_sha256(prompt)
        if self.tokens_in + self.tokens_out >= self.max_tokens:
            raise BudgetExceeded("MAX_TOKENS_PER_RUN exceeded")
        if self.tool_calls >= self.max_tool_calls:
            raise BudgetExceeded("MAX_TOOL_CALLS exceeded")
        self._cost()

        started = time.perf_counter()
        if self.mode == "replay":
            output = {"claims": [], "ruled_out": [], "missing_evidence_hints": [], "findings": []}
        elif self.mode == "ollama":
            output = self._ollama(prompt)
        else:
            output = self._live(prompt)

        latency = int((time.perf_counter() - started) * 1000)
        prompt_tokens = max(1, len(prompt) // 4)
        output_tokens = max(1, len(json.dumps(output, sort_keys=True)) // 4)
        self.tokens_in += prompt_tokens
        self.tokens_out += output_tokens
        self.tool_calls += 1
        projected = self.tokens_in + self.tokens_out
        if projected > self.max_tokens:
            raise BudgetExceeded("MAX_TOKENS_PER_RUN exceeded")
        manifest = UsageManifest(
            exact_mode=self.mode,
            model_version=self.model,
            prompt_sha256=sha,
            seed=self.seed,
            temperature=self.temperature,
            tokens_in=prompt_tokens,
            tokens_out=output_tokens,
            tool_calls=1,
            latency_ms=latency,
            tokens_saved_by_triage=tokens_saved,
            estimated_cost_usd=(prompt_tokens + output_tokens) * self._cost(),
        )
        self.manifests.append(manifest)
        return output

    def usage(self, tokens_saved: int = 0) -> UsageManifest:
        cost = sum(item.estimated_cost_usd for item in self.manifests)
        return UsageManifest(
            exact_mode=self.mode,
            model_version=self.model,
            prompt_sha256=";".join(item.prompt_sha256 for item in self.manifests),
            seed=self.seed,
            temperature=self.temperature,
            tokens_in=sum(item.tokens_in for item in self.manifests),
            tokens_out=sum(item.tokens_out for item in self.manifests),
            tool_calls=sum(item.tool_calls for item in self.manifests),
            latency_ms=sum(item.latency_ms for item in self.manifests),
            tokens_saved_by_triage=tokens_saved,
            estimated_cost_usd=cost,
        )

    def _request_with_retry(self, request: Any) -> Any:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    return json.loads(response.read().decode("utf-8"))
            except Exception as exc:
                status = getattr(exc, "code", None)
                if status not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise
                delay = (2 ** attempt) + random.random()
                time.sleep(delay)

    def _live(self, prompt: str) -> dict[str, Any]:
        if self.provider == "anthropic":
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                raise RuntimeError("ANTHROPIC_API_KEY is required in live mode")
            body = json.dumps({"model": self.model, "max_tokens": 1024, "messages": [{"role": "user", "content": prompt}]}).encode()
            request = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=body,
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            )
        else:
            api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise RuntimeError("GOOGLE_API_KEY/GEMINI_API_KEY is required in live mode")
            body = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            }).encode()
            request = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1/models/{self.model}:generateContent",
                data=body,
                headers={"x-goog-api-key": api_key, "content-type": "application/json"},
            )
        response = self._request_with_retry(request)
        if self.provider == "anthropic":
            content = "".join(block.get("text", "") for block in response.get("content", []))
        else:
            content = response["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(content)

    def _ollama(self, prompt: str) -> dict[str, Any]:
        endpoint = os.getenv("OLLAMA_ENDPOINT", "http://localhost:11434/api/generate")
        body = json.dumps({"model": self.model, "prompt": prompt, "stream": False, "format": "json"}).encode()
        request = urllib.request.Request(endpoint, data=body, headers={"content-type": "application/json"})
        response = self._request_with_retry(request)
        return json.loads(response["response"])
