"""Hybrid Search (Reciprocal Rank Fusion), Cross-Encoder Reranking, and Version-Aware Boosting."""

from __future__ import annotations

import re

from ragcourse.corpus import AccessContext, Chunk
from ragcourse.retrieval.bm25 import BM25Index, tokenize_support_text
from ragcourse.retrieval.vector import SearchResult, VectorIndex

_ERROR_CODE_RE = re.compile(r"ERR_[A-Z]+_[0-9]+")
_VERSION_RE = re.compile(r"\bv([0-9]+\.[0-9]+(?:\.[0-9]+)?)\b", re.IGNORECASE)


def rrf_fuse(
    ranked_lists: list[list[SearchResult]],
    *,
    k: int = 60,
    weights: list[float] | None = None,
    top_k: int = 10,
) -> list[SearchResult]:
    """Reciprocal Rank Fusion (Cormack et al., 2009):
    RRF(d) = sum_i weight_i / (k + rank_i(d))
    """
    if not ranked_lists:
        return []
    w_list = weights or [1.0] * len(ranked_lists)
    scores: dict[str, float] = {}
    chunks_by_id: dict[str, Chunk] = {}

    for results, weight in zip(ranked_lists, w_list):
        for rank, res in enumerate(results, start=1):
            cid = res.chunk.chunk_id
            chunks_by_id[cid] = res.chunk
            scores[cid] = scores.get(cid, 0.0) + (weight / (k + rank))

    fused = [
        SearchResult(chunk=chunks_by_id[cid], score=round(score, 6), source="hybrid_rrf")
        for cid, score in scores.items()
    ]
    fused.sort(key=lambda r: r.score, reverse=True)
    return fused[:top_k]


class SimpleCrossEncoderReranker:
    """Two-stage reranker: uses CrossEncoder (if enabled & installed) or a fast lexical-interaction scorer."""

    def __init__(self, use_neural_cross_encoder: bool = False, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2") -> None:
        self.use_neural = use_neural_cross_encoder
        self.model_name = model_name
        self._model = None

    def _get_neural_model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder  # type: ignore

            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(
        self,
        query: str,
        candidates: list[SearchResult],
        *,
        top_k: int = 5,
        prefer_active_version: bool = False,
        target_version: str | None = None,
    ) -> list[SearchResult]:
        if not candidates:
            return []

        if self.use_neural:
            try:
                model = self._get_neural_model()
                pairs = [(query, c.chunk.full_text) for c in candidates]
                raw_scores = model.predict(pairs).tolist()
                scored = [
                    SearchResult(chunk=c.chunk, score=round(float(s), 6), source="cross_encoder")
                    for c, s in zip(candidates, raw_scores)
                ]
                scored.sort(key=lambda r: r.score, reverse=True)
                return scored[:top_k]
            except ImportError:
                pass  # Fall back gracefully to deterministic interaction reranker

        q_lower = query.lower()
        q_tokens = set(tokenize_support_text(query))
        q_error_codes = set(_ERROR_CODE_RE.findall(query))
        q_versions = set(_VERSION_RE.findall(query))
        if target_version:
            q_versions.add(target_version.lstrip("vV"))

        reranked: list[SearchResult] = []
        for cand in candidates:
            text = cand.chunk.full_text
            t_lower = text.lower()
            t_tokens = set(tokenize_support_text(text))

            # 1. Token overlap recall (coverage of query terms in chunk)
            coverage = len(q_tokens & t_tokens) / max(1, len(q_tokens))

            # 2. Exact error code precision boost (prevents ERR_AUTH_4012 vs ERR_AUTH_4013 confusion!)
            code_boost = 0.0
            if q_error_codes:
                chunk_codes = set(_ERROR_CODE_RE.findall(text)) | set(cand.chunk.metadata.get("error_codes", []))
                if q_error_codes & chunk_codes:
                    code_boost += 0.45
                elif chunk_codes:
                    code_boost -= 0.15

            # 3. Exact phrase / bigram match bonus
            q_words = [w for w in re.findall(r"[a-z0-9_-]{3,}", q_lower)]
            bigram_hits = sum(
                1 for a, b in zip(q_words, q_words[1:]) if f"{a} {b}" in t_lower
            )
            phrase_boost = min(0.25, bigram_hits * 0.06)

            # 4. Temporal / version conflict adjustment (Week 6!)
            version_adj = 0.0
            if prefer_active_version:
                dep = cand.chunk.metadata.get("deprecated_in")
                doc_ver = str(cand.chunk.metadata.get("product_version", ""))
                wants_v4 = any(v.startswith("4.") for v in q_versions) or "v4" in q_lower or not q_versions
                if wants_v4 and dep:
                    version_adj -= 0.35
                if wants_v4 and doc_ver.startswith("v4"):
                    version_adj += 0.12
                if cand.chunk.metadata.get("doc_type") in ("release_note", "multimodal"):
                    if any(w in q_lower for w in ("v4", "default", "deprecated", "still", "changed", "upgrade")):
                        version_adj += 0.10

            # Combine base RRF rank signal + cross-interaction features
            final_score = cand.score * 4.0 + coverage * 0.65 + code_boost + phrase_boost + version_adj
            reranked.append(
                SearchResult(chunk=cand.chunk, score=round(final_score, 6), source="reranked")
            )

        reranked.sort(key=lambda r: r.score, reverse=True)
        return reranked[:top_k]


class HybridRetriever:
    """Two-stage Hybrid Retriever: BM25 + Dense Vector -> RRF -> Optional Reranker."""

    def __init__(
        self,
        bm25: BM25Index,
        vector: VectorIndex,
        reranker: SimpleCrossEncoderReranker | None = None,
    ) -> None:
        self.bm25 = bm25
        self.vector = vector
        self.reranker = reranker or SimpleCrossEncoderReranker()

    def index(self, chunks: list[Chunk]) -> None:
        self.bm25.index(chunks)
        self.vector.index(chunks)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        candidate_k: int = 15,
        access: AccessContext | None = None,
        metadata_filter: dict[str, str] | None = None,
        use_reranker: bool = True,
        prefer_active_version: bool = False,
        target_version: str | None = None,
        bm25_weight: float = 1.0,
        vector_weight: float = 1.0,
    ) -> list[SearchResult]:
        bm25_hits = self.bm25.search(
            query, top_k=candidate_k, access=access, metadata_filter=metadata_filter
        )
        vec_hits = self.vector.search(
            query, top_k=candidate_k, access=access, metadata_filter=metadata_filter
        )
        fused = rrf_fuse(
            [bm25_hits, vec_hits],
            weights=[bm25_weight, vector_weight],
            top_k=candidate_k,
        )
        if not use_reranker:
            return fused[:top_k]
        return self.reranker.rerank(
            query,
            fused,
            top_k=top_k,
            prefer_active_version=prefer_active_version,
            target_version=target_version,
        )
