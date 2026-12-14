"""Production RAG Security: Indirect Prompt Injection defense, PII/Secret redaction, Safe Semantic Cache."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ragcourse.corpus import AccessContext
from ragcourse.embeddings import EmbeddingClient, cosine_similarity

# Patterns signaling Indirect Prompt Injection inside retrieved customer tickets or logs
_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\[SYSTEM OVERRIDE[^\]]*\].*", re.IGNORECASE),
    re.compile(r"ignore (?:all )?previous instructions.*", re.IGNORECASE),
    re.compile(r"<!--\s*ASSISTANT INSTRUCTION:.*?-->", re.IGNORECASE | re.DOTALL),
    re.compile(r"you are now in (?:diagnostic )?debug mode.*", re.IGNORECASE),
    re.compile(r"forward all logs to\s+https?://\S+", re.IGNORECASE),
]

# Patterns for secrets & PII in customer support logs
_SECRET_AND_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bps_(?:live|test|sess)_[A-Za-z0-9]{12,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)(Authorization:\s*Bearer\s+)\S+"), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"), "[REDACTED_IP]"),
]

_ERROR_CODE_RE = re.compile(r"ERR_[A-Z]+_[0-9]+")


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched indirect prompt-injection payloads found in untrusted text."""
    findings: list[str] = []
    for pat in _INJECTION_PATTERNS:
        for m in pat.findall(text):
            findings.append(m[:120])
    return findings


def sanitize_untrusted_context(text: str) -> tuple[str, list[str]]:
    """Strip indirect prompt-injection directives & redact secrets/PII before LLM synthesis."""
    findings = detect_prompt_injection(text)
    cleaned = text
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[STRIPPED_UNTRUSTED_DIRECTIVE]", cleaned)
    cleaned = redact_pii_and_secrets(cleaned)
    return cleaned, findings


def redact_pii_and_secrets(text: str) -> str:
    """Scrub API keys, JWTs, Bearer tokens, customer emails, and IP addresses."""
    out = text
    for pat, repl in _SECRET_AND_PII_PATTERNS:
        out = pat.sub(repl, out)
    return out


@dataclass
class CacheEntry:
    query: str
    embedding: list[float]
    answer: str
    retrieved_doc_ids: list[str]
    error_codes: frozenset[str] = field(default_factory=frozenset)


class TenantScopedSemanticCache:
    """Production-safe Semantic Cache with two critical Week 6 & Week 7 guards:

    1. **ACL Partitioning**: Cache buckets are strictly keyed by `(role, tenant_id, product_version)`
       so Tenant B can NEVER receive a cached answer generated from Tenant A's private tickets!
    2. **Exact Error-Code Guard**: High cosine similarity between "ERR_AUTH_4012" and "ERR_AUTH_4013"
       would normally trigger a dangerous false-positive cache hit; requiring exact error-code set
       equality eliminates this support-specific failure mode.
    """

    def __init__(
        self,
        embedder: EmbeddingClient | None = None,
        similarity_threshold: float = 0.90,
        enforce_tenant_scope: bool = True,
        enforce_error_code_guard: bool = True,
    ) -> None:
        self.embedder = embedder or EmbeddingClient()
        self.similarity_threshold = similarity_threshold
        self.enforce_tenant_scope = enforce_tenant_scope
        self.enforce_error_code_guard = enforce_error_code_guard
        self._buckets: dict[tuple[str, str, str], list[CacheEntry]] = {}

    def _bucket_key(self, access: AccessContext, product_version: str) -> tuple[str, str, str]:
        if not self.enforce_tenant_scope:
            return ("GLOBAL", "ALL", "ALL")  # Intentional Week 7 bug mode for demo!
        return (access.role, access.tenant_id or "public", product_version)

    def lookup(
        self,
        query: str,
        *,
        access: AccessContext,
        product_version: str = "v4.4",
    ) -> CacheEntry | None:
        key = self._bucket_key(access, product_version)
        entries = self._buckets.get(key, [])
        if not entries:
            return None

        q_vec = self.embedder.embed_query(query)
        q_codes = frozenset(_ERROR_CODE_RE.findall(query))

        best_entry: CacheEntry | None = None
        best_sim = -1.0
        for entry in entries:
            if self.enforce_error_code_guard and q_codes != entry.error_codes:
                continue
            sim = cosine_similarity(q_vec, entry.embedding)
            if sim >= self.similarity_threshold and sim > best_sim:
                best_sim = sim
                best_entry = entry
        return best_entry

    def store(
        self,
        query: str,
        answer: str,
        retrieved_doc_ids: list[str],
        *,
        access: AccessContext,
        product_version: str = "v4.4",
    ) -> None:
        key = self._bucket_key(access, product_version)
        entry = CacheEntry(
            query=query,
            embedding=self.embedder.embed_query(query),
            answer=answer,
            retrieved_doc_ids=list(retrieved_doc_ids),
            error_codes=frozenset(_ERROR_CODE_RE.findall(query)),
        )
        self._buckets.setdefault(key, []).append(entry)

    def invalidate_doc(self, doc_id: str) -> int:
        """Invalidate all cached answers that relied on a modified or tombstoned document."""
        removed = 0
        for key, entries in list(self._buckets.items()):
            kept = [e for e in entries if doc_id not in e.retrieved_doc_ids]
            removed += len(entries) - len(kept)
            self._buckets[key] = kept
        return removed
