"""From-scratch Okapi BM25 lexical search engine with software-support-aware tokenization."""

from __future__ import annotations

import math
import re
from collections import Counter

from ragcourse.corpus import AccessContext, Chunk
from ragcourse.retrieval.vector import SearchResult

# Preserves exact error codes (ERR_AUTH_4012), config keys (clock_skew_leeway_sec),
# versions (v4.4), CLI flags (--skip-preflight-cache-miss), and URL paths (/v4/auth/jwks/refresh).
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_./:-]*[a-z0-9]|[a-z0-9]+", re.IGNORECASE)


def tokenize_support_text(text: str) -> list[str]:
    """Tokenize software support text while keeping error codes, flags, and versions intact."""
    raw = _TOKEN_RE.findall(text.lower())
    tokens: list[str] = []
    for tok in raw:
        tokens.append(tok)
        # Also emit sub-parts for snake_case / hyphenated identifiers so partial matches still hit
        if "_" in tok or "-" in tok or "/" in tok:
            parts = [p for p in re.split(r"[_/:-]+", tok) if len(p) >= 2]
            if len(parts) > 1:
                tokens.extend(parts)
    return tokens


class BM25Index:
    """Okapi BM25 lexical retriever implemented cleanly from first principles.

    Score(q, d) = sum_{t in q} IDF(t) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * |d| / avgdl))
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.chunks: list[Chunk] = []
        self._doc_tfs: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        self._df: Counter[str] = Counter()
        self._avgdl: float = 0.0

    def index(self, chunks: list[Chunk]) -> None:
        self.chunks = list(chunks)
        self._doc_tfs = []
        self._doc_lens = []
        self._df = Counter()

        for ch in self.chunks:
            toks = tokenize_support_text(ch.full_text)
            tf = Counter(toks)
            self._doc_tfs.append(tf)
            self._doc_lens.append(len(toks))
            for term in tf.keys():
                self._df[term] += 1

        self._avgdl = (sum(self._doc_lens) / len(self._doc_lens)) if self._doc_lens else 1.0

    def _idf(self, term: str) -> float:
        n = len(self.chunks)
        df = self._df.get(term, 0)
        if df == 0 or n == 0:
            return 0.0
        # Robertson-Sparck Jones smooth IDF (always >= 0)
        return math.log(1.0 + (n - df + 0.5) / (df + 0.5))

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        access: AccessContext | None = None,
        metadata_filter: dict[str, str] | None = None,
    ) -> list[SearchResult]:
        """Search indexed chunks with optional strict ACL pre-filtering."""
        q_tokens = tokenize_support_text(query)
        if not q_tokens or not self.chunks:
            return []

        scored: list[SearchResult] = []
        for idx, ch in enumerate(self.chunks):
            if ch.metadata.get("is_tombstoned"):
                continue
            if access is not None and not access.can_access(ch):
                continue
            if metadata_filter:
                if any(ch.metadata.get(k) != v for k, v in metadata_filter.items()):
                    continue

            tf_map = self._doc_tfs[idx]
            dl = self._doc_lens[idx]
            score = 0.0
            for term in set(q_tokens):
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                idf = self._idf(term)
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / self._avgdl))
                score += idf * (tf * (self.k1 + 1.0)) / denom

            if score > 0.0:
                scored.append(SearchResult(chunk=ch, score=round(score, 6), source="bm25"))

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]
