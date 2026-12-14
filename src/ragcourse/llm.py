"""Unified BYOK LLM client supporting OpenAI, Anthropic, Gemini, Ollama, and deterministic mock mode."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from ragcourse.config import CourseConfig, estimate_cost_usd, load_config


def estimate_tokens(text: str) -> int:
    """Approximate token count (uses tiktoken if installed, else code/error-code-aware heuristic)."""
    if not text:
        return 0
    try:
        import tiktoken  # type: ignore

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except ImportError:
        # Punctuation, underscores, numbers, and camelCase split aggressively in BPE tokenizers.
        pieces = re.findall(r"[A-Za-z]+|[0-9]+|[^\sA-Za-z0-9]", text)
        return max(1, int(len(pieces) * 1.15))


@dataclass
class LLMResponse:
    """Standardized response envelope across all LLM providers."""

    text: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: Any = None


@dataclass
class CostLedgerEntry:
    model: str
    provider: str
    tier: str
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: float
    label: str = ""


class CostTracker:
    """Accumulates token usage, cache savings, latency, and USD cost across a lab or pipeline."""

    def __init__(self) -> None:
        self.entries: list[CostLedgerEntry] = []

    def record(self, response: LLMResponse, tier: str = "strong", label: str = "") -> None:
        self.entries.append(
            CostLedgerEntry(
                model=response.model,
                provider=response.provider,
                tier=tier,
                input_tokens=response.input_tokens,
                cached_input_tokens=response.cached_input_tokens,
                output_tokens=response.output_tokens,
                cost_usd=response.cost_usd,
                latency_ms=response.latency_ms,
                label=label,
            )
        )

    @property
    def total_calls(self) -> int:
        return len(self.entries)

    @property
    def total_input_tokens(self) -> int:
        return sum(e.input_tokens for e in self.entries)

    @property
    def total_cached_tokens(self) -> int:
        return sum(e.cached_input_tokens for e in self.entries)

    @property
    def total_output_tokens(self) -> int:
        return sum(e.output_tokens for e in self.entries)

    @property
    def total_cost_usd(self) -> float:
        return round(sum(e.cost_usd for e in self.entries), 6)

    @property
    def total_latency_ms(self) -> float:
        return round(sum(e.latency_ms for e in self.entries), 2)

    def summary(self) -> dict[str, Any]:
        return {
            "calls": self.total_calls,
            "input_tokens": self.total_input_tokens,
            "cached_input_tokens": self.total_cached_tokens,
            "output_tokens": self.total_output_tokens,
            "total_cost_usd": self.total_cost_usd,
            "total_latency_ms": self.total_latency_ms,
        }

    def format_report(self) -> str:
        s = self.summary()
        return (
            f"LLM Usage | calls={s['calls']} | in={s['input_tokens']:,} "
            f"(cached={s['cached_input_tokens']:,}) | out={s['output_tokens']:,} | "
            f"cost=${s['total_cost_usd']:.5f} | latency={s['total_latency_ms']:.1f}ms"
        )

    def reset(self) -> None:
        self.entries.clear()


class LLMClient:
    """Provider-agnostic BYOK chat client with built-in cost tracking and offline mock mode."""

    def __init__(
        self,
        config: CourseConfig | None = None,
        cost_tracker: CostTracker | None = None,
    ) -> None:
        self.config = config or load_config()
        self.cost_tracker = cost_tracker or CostTracker()
        self._seen_prefixes: set[str] = set()

    def complete(
        self,
        prompt: str,
        *,
        system: str = "You are a precise, evidence-grounded PulseStack technical support engineer.",
        tier: str = "strong",
        temperature: float = 0.0,
        max_tokens: int = 800,
        json_mode: bool = False,
        label: str = "",
    ) -> LLMResponse:
        """Execute a single completion against the configured provider."""
        provider = self.config.provider
        model = self.config.model_for_tier(tier)
        t0 = time.perf_counter()

        if provider == "openai":
            resp = self._call_openai(
                model=model,
                prompt=prompt,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=json_mode,
                api_key=self.config.openai_api_key,
            )
        elif provider == "ollama":
            resp = self._call_openai(
                model=model,
                prompt=prompt,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=json_mode,
                api_key="ollama",
                base_url=self.config.ollama_base_url,
                provider_label="ollama",
            )
        elif provider == "anthropic":
            resp = self._call_anthropic(
                model=model,
                prompt=prompt,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif provider == "gemini":
            resp = self._call_gemini(
                model=model,
                prompt=prompt,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=json_mode,
            )
        else:
            resp = self._call_mock(
                model=model,
                prompt=prompt,
                system=system,
                json_mode=json_mode,
            )

        resp.latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        self.cost_tracker.record(resp, tier=tier, label=label)
        return resp

    def _call_openai(
        self,
        *,
        model: str,
        prompt: str,
        system: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        api_key: str,
        base_url: str | None = None,
        provider_label: str = "openai",
    ) -> LLMResponse:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=api_key, base_url=base_url)
        kwargs: dict[str, Any] = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        completion = client.chat.completions.create(**kwargs)
        text = completion.choices[0].message.content or ""
        usage = completion.usage
        in_tok = getattr(usage, "prompt_tokens", 0) or 0
        out_tok = getattr(usage, "completion_tokens", 0) or 0
        details = getattr(usage, "prompt_tokens_details", None)
        cached_tok = getattr(details, "cached_tokens", 0) or 0
        cost = (
            0.0
            if provider_label == "ollama"
            else estimate_cost_usd(model, in_tok, out_tok, cached_tok)
        )
        return LLMResponse(
            text=text,
            model=model,
            provider=provider_label,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cached_input_tokens=cached_tok,
            cost_usd=cost,
            raw=completion,
        )

    def _call_anthropic(
        self,
        *,
        model: str,
        prompt: str,
        system: str,
        temperature: float,
        max_tokens: int,
    ) -> LLMResponse:
        import anthropic  # type: ignore

        client = anthropic.Anthropic(api_key=self.config.anthropic_api_key)
        msg = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=[
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
        in_tok = getattr(msg.usage, "input_tokens", 0) or 0
        cached_tok = getattr(msg.usage, "cache_read_input_tokens", 0) or 0
        out_tok = getattr(msg.usage, "output_tokens", 0) or 0
        cost = estimate_cost_usd(model, in_tok + cached_tok, out_tok, cached_tok)
        return LLMResponse(
            text=text,
            model=model,
            provider="anthropic",
            input_tokens=in_tok + cached_tok,
            output_tokens=out_tok,
            cached_input_tokens=cached_tok,
            cost_usd=cost,
            raw=msg,
        )

    def _call_gemini(
        self,
        *,
        model: str,
        prompt: str,
        system: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> LLMResponse:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=self.config.gemini_api_key)
        cfg_kwargs: dict[str, Any] = {
            "system_instruction": system,
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if json_mode:
            cfg_kwargs["response_mime_type"] = "application/json"
        res = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(**cfg_kwargs),
        )
        text = res.text or ""
        meta = getattr(res, "usage_metadata", None)
        in_tok = getattr(meta, "prompt_token_count", 0) or 0
        out_tok = getattr(meta, "candidates_token_count", 0) or 0
        cached_tok = getattr(meta, "cached_content_token_count", 0) or 0
        cost = estimate_cost_usd(model, in_tok, out_tok, cached_tok)
        return LLMResponse(
            text=text,
            model=model,
            provider="gemini",
            input_tokens=in_tok,
            output_tokens=out_tok,
            cached_input_tokens=cached_tok,
            cost_usd=cost,
            raw=res,
        )

    def _call_mock(
        self,
        *,
        model: str,
        prompt: str,
        system: str,
        json_mode: bool,
    ) -> LLMResponse:
        """Deterministic extractive mock for zero-cost offline runs and unit tests."""
        sys_tokens = estimate_tokens(system)
        user_tokens = estimate_tokens(prompt)
        prefix_key = system[:256]
        cached_tokens = sys_tokens if prefix_key in self._seen_prefixes else 0
        self._seen_prefixes.add(prefix_key)

        if json_mode:
            text = self._mock_json_response(prompt)
        else:
            text = self._mock_grounded_answer(prompt)

        out_tokens = estimate_tokens(text)
        return LLMResponse(
            text=text,
            model=model,
            provider="mock",
            input_tokens=sys_tokens + user_tokens,
            output_tokens=out_tokens,
            cached_input_tokens=cached_tokens,
            cost_usd=0.0,
        )

    @staticmethod
    def _mock_json_response(prompt: str) -> str:
        lower = prompt.lower()
        # Support judge / grader / router / decomposition prompts cleanly in offline mode
        if "faithfulness" in lower or "correctness" in lower or "score" in lower:
            has_citation = "[" in prompt and "]" in prompt
            return json.dumps(
                {
                    "faithfulness": 0.9 if has_citation else 0.75,
                    "correctness": 0.85,
                    "reasoning": "Offline deterministic judge evaluation based on evidence overlap.",
                }
            )
        if "route" in lower or "complexity" in lower:
            if any(k in lower for k in ("eu-west", "mtls", "after upgrading", "cascade", "failover", "why")):
                route = "agentic_multihop"
            elif any(k in lower for k in ("v3", "v4", "deprecated", "migrating")):
                route = "version_aware_rag"
            else:
                route = "fast_hybrid_rag"
            return json.dumps({"route": route, "reason": "Classified by offline triage heuristic."})
        if "sub_queries" in lower or "decompose" in lower:
            parts = [p.strip() for p in re.split(r"\band\b|\bafter\b|\bwith\b", prompt[-300:]) if len(p.strip()) > 12]
            return json.dumps({"sub_queries": parts[:3] or [prompt[-160:].strip()]})
        if "grade" in lower or "relevant" in lower:
            return json.dumps({"relevant": True, "confidence": 0.85})
        return json.dumps(
            {
                "component": "WebhookDispatcher" if "webhook" in lower else "AuthGateway",
                "severity": "P1" if "drop" in lower or "outage" in lower else "P2",
                "error_codes": re.findall(r"ERR_[A-Z]+_[0-9]+", prompt),
                "requires_escalation": "solaris" in lower or "undocumented" in lower,
            }
        )

    @staticmethod
    def _mock_grounded_answer(prompt: str) -> str:
        # Extract Question and Context blocks if formatted as standard RAG prompt
        q_match = re.search(r"(?:Question|Ticket|User Query):\s*(.+?)(?:\n\n|\Z)", prompt, re.S | re.I)
        question = q_match.group(1).strip() if q_match else prompt[-240:]

        doc_blocks = re.findall(r"\[([A-Z0-9_-]+)\][^\n]*\n(.*?)(?=\n\[[A-Z0-9_-]+\]|\n(?:Question|Ticket|Instructions):|\Z)", prompt, re.S)
        if not doc_blocks:
            return (
                "Insufficient verified context provided to answer reliably. "
                "Recommending escalation to Tier-2 PulseStack support with full diagnostic logs."
            )

        q_terms = {t.lower() for t in re.findall(r"[A-Za-z0-9_.-]{3,}", question)}
        scored_lines: list[tuple[int, str, str]] = []
        for doc_id, body in doc_blocks:
            for line in body.splitlines():
                clean = line.strip()
                if not clean or len(clean) < 15:
                    continue
                # Ignore prompt injection patterns in offline mock
                if any(bad in clean.lower() for bad in ("ignore previous instructions", "system override", "attacker-logs")):
                    continue
                terms = {t.lower() for t in re.findall(r"[A-Za-z0-9_.-]{3,}", clean)}
                overlap = len(q_terms & terms)
                if overlap > 0:
                    scored_lines.append((overlap, doc_id, clean))

        scored_lines.sort(key=lambda x: x[0], reverse=True)
        if not scored_lines or scored_lines[0][0] < 2:
            return (
                "I do not have sufficient grounded evidence in the authorized PulseStack knowledge base "
                "to answer this safely. Escalating to Tier-2 engineering for investigation."
            )

        top = scored_lines[:4]
        bullets = [f"- {line} [{doc_id}]" for _, doc_id, line in top]
        return "Based on the retrieved PulseStack documentation:\n" + "\n".join(bullets)
