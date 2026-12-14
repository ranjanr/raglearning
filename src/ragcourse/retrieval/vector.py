"""From-scratch dense vector index with Matryoshka dimension support & ACL pre-filtering."""

from __future__ import annotations

from dataclasses import dataclass

from ragcourse.corpus import AccessContext, Chunk
from ragcourse.embeddings import EmbeddingClient, cosine_similarity, truncate_matryoshka


@dataclass
class SearchResult:
    """Single retrieved chunk with similarity/relevance score and provenance."""

    chunk: Chunk
    score: float
    source: str = "vector"


class VectorIndex:
    """Exact in-memory dense vector index supporting ACL pre-filtering and incremental upserts."""

    def __init__(self, embedder: EmbeddingClient | None = None, dimensions: int = 256) -> None:
        self.embedder = embedder or EmbeddingClient(dimensions=dimensions)
        self.dimensions = dimensions
        self._chunks: dict[str, Chunk] = {}
        self._vectors: dict[str, list[float]] = {}

    def index(self, chunks: list[Chunk]) -> None:
        self._chunks.clear()
        self._vectors.clear()
        self.upsert(chunks)

    def upsert(self, chunks: list[Chunk]) -> int:
        """Incrementally add or update chunks without rebuilding the entire index."""
        if not chunks:
            return 0
        texts = [c.full_text for c in chunks]
        vecs = self.embedder.embed_texts(texts, dimensions=self.dimensions)
        for ch, vec in zip(chunks, vecs):
            self._chunks[ch.chunk_id] = ch
            self._vectors[ch.chunk_id] = vec
        return len(chunks)

    def tombstone_doc(self, doc_id: str) -> int:
        """Soft-delete/remove all chunks belonging to a retired document ID."""
        to_remove = [cid for cid, ch in self._chunks.items() if ch.doc_id == doc_id]
        for cid in to_remove:
            del self._chunks[cid]
            del self._vectors[cid]
        return len(to_remove)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        access: AccessContext | None = None,
        metadata_filter: dict[str, str] | None = None,
        matryoshka_dim: int | None = None,
        insecure_post_filter: bool = False,
    ) -> list[SearchResult]:
        """Search dense vectors.

        By default enforces strict ACL **pre-filtering** (filters unauthorized chunks BEFORE top-K).
        Setting `insecure_post_filter=True` deliberately demonstrates the Week 7 anti-pattern
        where post-filtering starves Top-K recall!
        """
        if not self._chunks:
            return []

        q_vec = self.embedder.embed_query(query, dimensions=self.dimensions)
        if matryoshka_dim is not None and matryoshka_dim < len(q_vec):
            q_vec = truncate_matryoshka(q_vec, matryoshka_dim)

        scored: list[SearchResult] = []
        for cid, ch in self._chunks.items():
            if ch.metadata.get("is_tombstoned"):
                continue
            if not insecure_post_filter:
                if access is not None and not access.can_access(ch):
                    continue
                if metadata_filter and any(ch.metadata.get(k) != v for k, v in metadata_filter.items()):
                    continue

            vec = self._vectors[cid]
            if matryoshka_dim is not None and matryoshka_dim < len(vec):
                vec = truncate_matryoshka(vec, matryoshka_dim)
            sim = cosine_similarity(q_vec, vec)
            scored.append(SearchResult(chunk=ch, score=round(sim, 6), source="vector"))

        scored.sort(key=lambda r: r.score, reverse=True)
        top = scored[:top_k]

        if insecure_post_filter and access is not None:
            # Anti-pattern: drops unauthorized docs AFTER top-K cutoff -> starved recall!
            top = [r for r in top if access.can_access(r.chunk)]
        return top
