"""Unified embedding client supporting OpenAI, Gemini, SentenceTransformers, and deterministic local vectors."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Sequence

from ragcourse.config import CourseConfig, load_config

# Lightweight domain synonym groups so deterministic offline embeddings capture basic semantic proximity
# (e.g., "login" ~ "authentication", "dropped" ~ "lost", "certificate" ~ "cert") while still differing from exact lexical match.
_SEMANTIC_CLUSTERS: dict[str, list[str]] = {
    "auth_cluster": ["login", "signin", "sso", "saml", "oidc", "jwt", "token", "okta", "auth", "authentication", "session"],
    "webhook_cluster": ["webhook", "callback", "delivery", "event", "payload", "hmac", "signature", "retry", "duplicate"],
    "tls_cluster": ["tls", "mtls", "ssl", "certificate", "cert", "ca", "truststore", "handshake", "rotation", "jwks"],
    "perf_cluster": ["latency", "slow", "timeout", "throttle", "cpu", "memory", "oom", "leak", "backpressure", "429", "burst"],
    "network_cluster": ["http2", "http/2", "keepalive", "proxy", "edgeproxy", "stream", "reset", "drop", "dropped", "silent"],
    "version_cluster": ["upgrade", "upgraded", "migration", "deprecated", "breaking", "v3", "v4", "rollback", "downgrade"],
    "billing_cluster": ["billing", "quota", "invoice", "spike", "metering", "idempotency", "plan", "limit"],
}

_TOKEN_TO_CLUSTER: dict[str, str] = {}
for _cname, _words in _SEMANTIC_CLUSTERS.items():
    for _w in _words:
        _TOKEN_TO_CLUSTER[_w] = _cname


def dot_product(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def l2_norm(v: Sequence[float]) -> float:
    return math.sqrt(sum(x * x for x in v))


def normalize_vector(v: Sequence[float]) -> list[float]:
    norm = l2_norm(v)
    if norm == 0.0:
        return [0.0 for _ in v]
    return [x / norm for x in v]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    na = l2_norm(a)
    nb = l2_norm(b)
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot_product(a, b) / (na * nb)


def truncate_matryoshka(vec: Sequence[float], target_dim: int) -> list[float]:
    """Matryoshka Representation Learning (MRL) truncation + L2 re-normalization."""
    if target_dim <= 0 or target_dim > len(vec):
        raise ValueError(f"target_dim must be between 1 and {len(vec)}, got {target_dim}")
    return normalize_vector(vec[:target_dim])


class EmbeddingClient:
    """Provider-agnostic embedding wrapper with Matryoshka dimension support & zero-cost offline fallback."""

    def __init__(self, config: CourseConfig | None = None, dimensions: int = 256) -> None:
        self.config = config or load_config()
        self.dimensions = dimensions
        self._st_model = None

    def embed_texts(self, texts: list[str], dimensions: int | None = None) -> list[list[float]]:
        if not texts:
            return []
        dim = dimensions or self.dimensions
        provider = self.config.embedding_provider

        if provider == "openai":
            return self._embed_openai(texts, dim)
        if provider == "gemini":
            return self._embed_gemini(texts, dim)
        if provider == "local_st":
            return self._embed_sentence_transformers(texts, dim)
        return [self._embed_local_hash(t, dim) for t in texts]

    def embed_query(self, query: str, dimensions: int | None = None) -> list[float]:
        return self.embed_texts([query], dimensions=dimensions)[0]

    def _embed_openai(self, texts: list[str], dim: int) -> list[list[float]]:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=self.config.openai_api_key)
        kwargs: dict = {"model": self.config.embedding_model, "input": texts}
        if self.config.embedding_model.startswith("text-embedding-3"):
            kwargs["dimensions"] = dim
        res = client.embeddings.create(**kwargs)
        return [normalize_vector(item.embedding) for item in res.data]

    def _embed_gemini(self, texts: list[str], dim: int) -> list[list[float]]:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=self.config.gemini_api_key)
        res = client.models.embed_content(
            model=self.config.embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=dim),
        )
        return [normalize_vector(e.values) for e in res.embeddings]

    def _embed_sentence_transformers(self, texts: list[str], dim: int) -> list[list[float]]:
        from sentence_transformers import SentenceTransformer  # type: ignore

        if self._st_model is None:
            self._st_model = SentenceTransformer(self.config.local_st_model)
        vecs = self._st_model.encode(texts, normalize_embeddings=True).tolist()
        if dim < len(vecs[0]):
            return [truncate_matryoshka(v, dim) for v in vecs]
        return vecs

    @staticmethod
    def _embed_local_hash(text: str, dim: int) -> list[float]:
        """Deterministic feature-hashing dense vector (word + semantic-cluster + char-ngram).

        Intentionally designed to mirror real bi-encoder behavior for offline labs:
        strong on semantic concept clusters, softer on rare verbatim error codes than BM25.
        """
        vec = [0.0] * dim
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vec

        def _add_feature(feature: str, weight: float, low_band_only: bool = False) -> None:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            idx_raw = int.from_bytes(digest[:4], "little")
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            # Put high-level semantic features in lower dimensions too (simulating MRL energy packing)
            band = max(16, dim // 2) if low_band_only else dim
            vec[idx_raw % band] += sign * weight

        for tok in tokens:
            if len(tok) <= 1:
                continue
            # Rare error-code-like numeric suffixes get weaker dense weight (mirroring dense tokenizer dilution)
            w = 0.45 if tok.isdigit() else 1.0
            _add_feature(f"w:{tok}", w)
            cluster = _TOKEN_TO_CLUSTER.get(tok)
            if cluster:
                _add_feature(f"c:{cluster}", 1.8, low_band_only=True)
            if len(tok) >= 5:
                for i in range(len(tok) - 3):
                    _add_feature(f"g:{tok[i:i+4]}", 0.25)

        # Bigrams for phrase similarity
        for a, b in zip(tokens, tokens[1:]):
            _add_feature(f"bi:{a}_{b}", 0.6)

        return normalize_vector(vec)
