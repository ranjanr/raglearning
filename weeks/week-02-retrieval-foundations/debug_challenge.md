# Week 2 Debug Challenge: The Broken Stack Trace & Error-Code Blindness

## Incident Briefing

Support engineers report two infuriating bugs in your first vector-search deployment:

1. **Bug A (Missing Fix):** When a customer asks about `ERR_AUTH_4012`, retrieval returns the top half of `KB-AUTH-01` (describing the symptom and stack trace) — **without** the `auth.yaml` resolution block right below it! The LLM hallucinates a fake config key `jwt_timeout_ms: 60000`.
2. **Bug B (Error Code Swap):** When a customer asks about `ERR_AUTH_4013` (*"audience mismatch"*), your dense-only vector search returns `KB-AUTH-01` (`ERR_AUTH_4012`) at Rank #1 because both articles talk heavily about Okta, JWTs, OIDC, HTTP 401, and `AuthGateway`.

## Reproduce It Locally

Run this snippet from the repo root:
```python
from ragcourse.corpus import load_documents
from ragcourse.retrieval import chunk_fixed_size, VectorIndex, BM25Index, HybridRetriever

docs = [d for d in load_documents() if d.doc_id in ("KB-AUTH-01", "KB-AUTH-02", "KB-WH-01", "KB-KV-01")]

# Broken pipeline: naive 320-char fixed splitting + dense-only search
bad_chunks = chunk_fixed_size(docs, chunk_chars=320, overlap_chars=20)
vec = VectorIndex()
vec.index(bad_chunks)

hits = vec.search("How do I fix ERR_AUTH_4013?", top_k=2)
for h in hits:
    print(h.chunk.chunk_id, f"score={h.score:.3f}", "|", h.chunk.text[:100].replace("\n", " "))
```

## Your Diagnostic Tasks

1. Inspect `bad_chunks` for `KB-AUTH-01` and show exactly where the fenced YAML resolution block gets severed from the `ERR_AUTH_4012` heading.
2. Replace `chunk_fixed_size` with `chunk_structure_aware` + `add_contextual_prefixes`. Verify that **every** chunk of `KB-AUTH-01` and `KB-AUTH-02` now preserves intact code blocks and carries its explicit `error_codes` context.
3. Replace dense-only search with `HybridRetriever` (BM25 + Vector + RRF + Reranker) and verify `KB-AUTH-02` hits Rank #1 for `ERR_AUTH_4013` and `KB-AUTH-01` hits Rank #1 for `ERR_AUTH_4012`.

<details>
<summary>Click to reveal Reference Fix</summary>

```python
from ragcourse.retrieval import (
    BM25Index, HybridRetriever, VectorIndex,
    add_contextual_prefixes, chunk_structure_aware,
)

docs_by_id = {d.doc_id: d for d in docs}
good_chunks = add_contextual_prefixes(chunk_structure_aware(docs, max_chars=900), docs_by_id)
hybrid = HybridRetriever(BM25Index(), VectorIndex())
hybrid.index(good_chunks)

for code in ("ERR_AUTH_4012", "ERR_AUTH_4013"):
    top = hybrid.search(f"How do I fix {code}?", top_k=1)[0]
    print(code, "->", top.chunk.doc_id, top.chunk.chunk_id)
```

</details>
