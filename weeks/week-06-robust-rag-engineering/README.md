# Week 6: Engineering Robust Retrieval-Augmented Systems

> **Core Thesis:** Demos run on frozen folders of clean PDFs. Production software support runs on **living, contradictory, multimodal corpora** where articles are edited hourly, deprecated workarounds cause outages, screenshots carry the crucial error code, and incident storms hammer your API with identical tickets.

---

## Learning Objectives

By the end of Week 6, you will be able to:
1. Design **incremental ingestion pipelines** with content hashing, idempotent upserts, **soft-deletes/tombstoning**, and zero-downtime embedding migrations.
2. Solve **temporal & version-conflict retrieval** (preventing deprecated `v3.x` KBs from overriding `v4.x` release notes).
3. Architect **Multimodal Support RAG** for error screenshots, architecture diagrams, and compatibility tables — comparing **VLM Captioning + Structured Extraction** vs. **Vision-Native Retrieval (ColPali)**.
4. Enforce **claim-level inline citations** (`[KB-AUTH-01]`) and **calibrated abstention / Tier-2 escalation**.
5. Build a **production-safe Semantic Cache** — and prevent the infamous **error-code collision bug** (`ERR_AUTH_4012` hitting `ERR_AUTH_4013`'s cached answer!).

---

## 1. Production Ingestion: Incremental Sync, Tombstoning & Zero-Downtime Re-Indexing

Re-embedding 500,000 support tickets every night is slow, expensive, and leaves stale "ghost documents" live for hours.

```mermaid
flowchart LR
    Src[KB CMS / Zendesk / GitHub] --> Hash{SHA-256 Content Hash<br/>Changed?}
    Hash -->|Unchanged| Skip[Skip Re-Embedding]
    Hash -->|Modified / New| Upsert[Delete Old Chunk IDs →<br/>Upsert New Chunks →<br/>Invalidate Semantic Cache]
    Hash -->|Deleted / Unsafe| Tomb[Tombstone doc_id across<br/>Vector + BM25 + Graph + Cache]
```

### Four Non-Negotiable Ingestion Invariants
1. **Deterministic Content Hashing:** Hash `(doc_id, content, metadata_version)` so unchanged docs incur zero embedding cost.
2. **Atomic Upsert (`delete old chunks → insert new chunks`):** If an updated KB shrinks from 5 chunks to 3 chunks, failing to delete old chunks leaves stale "zombie chunks #4 and #5" in your index forever!
3. **Full-Stack Tombstoning:** When a dangerous KB like `KB-TOMBSTONED-01` (*"disable webhook signature check"*) is deleted, you must purge it from **all four layers**: Vector Index, BM25 Index, Knowledge Graph, AND Semantic Cache (`cache.invalidate_doc(doc_id)`).
4. **Blue/Green Embedding Model Migrations:** Never mix vectors from two different embedding models in one collection (cosine space is incompatible!). Stand up a shadow index `kb_v2_emb`, backfill asynchronously, verify on your Week 3 golden benchmark, then flip the read alias atomically.

---

## 2. Handling Conflicting & Temporal Knowledge (Tier 3 Mastery)

Software docs constantly contradict older versions (`KB-LEGACY-V3-01` says `X-Pulse-Retry-Count`; `REL-4.2` says `Pulse-Delivery-Attempt`). Relying solely on the LLM to sort it out fails whenever the legacy doc ranks #1!

**Layered Resolution Strategy:**
1. **Metadata Schema at Index Time:** Every document carries `product_version`, `effective_date`, `deprecated_in`, and `superseded_by`.
2. **Version-Aware Reranking:** Down-rank chunks with `deprecated_in != None` when the customer's deployment is on `v4.x`, and boost active `release_note` and `MM-TABLE-01` entries for default/upgrade questions.
3. **Explicit Conflict-Aware Synthesis Prompt:** Instruct the generator to explicitly acknowledge deprecations (*"In v4.2+, use `Pulse-Delivery-Attempt`; `X-Pulse-Retry-Count` from v3.x is deprecated"*) rather than silently picking whichever chunk came first.

---

## 3. Multimodal Support RAG: Screenshots, Architecture Diagrams & Tables

Customers rarely paste clean ASCII. They attach **console screenshots** (`auth_error_screenshot.svg`), **network flow diagrams** (`eu_west_http2_reset.svg`), and ask about **dense version matrices** (`MM-TABLE-01`).

### Two Production Approaches (2025–2026)

| Approach | How It Works | Strengths | Trade-offs |
| :--- | :--- | :--- | :--- |
| **Pipeline A: VLM-to-Structured-Text Extraction** | At index time, pass each diagram/screenshot through a Vision-Language Model (GPT-4.1 / Claude Sonnet / Gemini 2.5) to emit structured Markdown (OCR error codes, component edges, recommended fix), then index in Hybrid BM25 + Vector + Graph | Works seamlessly with BM25 exact error codes, Graph entities, and standard text LLMs; fast query latency | Quality depends on extraction prompt; may miss fine visual details not captured at index time |
| **Pipeline B: Vision-Native Late Interaction (ColPali / ColQwen)** | Embed document pages / screenshots *directly as image patch multi-vectors* (no fragile OCR/layout parser!) and score via ColBERT MaxSim; pass top-K page images straight to a VLM generator | Crushes complex multi-column PDFs, charts, and scanned tables without layout parsing bugs | Higher vector storage footprint; requires VLM at generation time; no exact BM25 unless paired with OCR |

> **Pragmatic Recommendation for Support Systems:** Use **VLM Structured Extraction + Hybrid BM25/Vector** for screenshots and architecture diagrams (so `ERR_AUTH_4013` and `mTLS-Terminator-v2` are lexically & graph-searchable!), and keep the original image URI in metadata so you can attach it directly to the VLM when visual verification is needed.

---

## 4. Verifiability, Inline Citations & Calibrated Abstention

Every technical claim must be **auditable in <5 seconds** by a human support engineer:
- Require inline bracketed citations `[KB-AUTH-01]` or `[INC-2026-019]`.
- Run a fast **post-hoc Citation Verifier** (`ragcourse.eval.citation_precision`) checking that **100% of cited IDs** exist in the actual retrieved set (blocking fabricated citations before sending to the customer!).
- Pair with **Calibrated Abstention**: when CRAG confidence falls below threshold, output a structured escalation note rather than guessing.

---

## 5. Multi-Layer Caching — And the Support Semantic-Cache Trap

During a regional outage ("eu-west webhooks down!"), 500 customers ask slight paraphrases of the same ticket in 10 minutes. **Semantic Caching** embeds incoming queries and serves cached answers when $\cos(q, q_{\text{cached}}) \ge 0.90$, cutting LLM spend and latency to ~5ms.

### The Classic Support Bug: Semantic Cache False-Positive Collision!
Look at these two tickets:
- Ticket A: *"How do we troubleshoot **ERR_AUTH_4012** on our Okta SSO login?"* → Fix: `clock_skew_leeway_sec: 60`
- Ticket B: *"How do we troubleshoot **ERR_AUTH_4013** on our Okta SSO login?"* → Fix: `aud = api://pulsestack-v4`

Their cosine similarity is **>0.94**! A naive semantic cache hands Ticket B the cached answer for `ERR_AUTH_4012` — actively breaking the customer's production login!

**Our Production Fix (`TenantScopedSemanticCache`):**
1. Extract exact identifier sets (error codes, product versions) and require **exact identifier equality** before returning a semantic cache hit.
2. Partition cache buckets by `(role, tenant_id, product_version)` (preventing cross-tenant cache leaks — which we red-team in Week 7!).
3. Wire `cache.invalidate_doc(doc_id)` into every KB edit and tombstone event.

---

## Week 6 Lab & Challenge

- **Reading Digest:** [readings.md](readings.md)
- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Test **Incremental Upsert & Full-Stack Tombstoning** (verify `KB-TOMBSTONED-01` disappears from Vector, BM25, Graph, AND Semantic Cache).
  2. Measure **Version-Aware Conflict Resolution** on all 12 Tier 3 queries (`prefer_active_version=False` vs `True`).
  3. Inspect and ingest the **Multimodal PulseStack Assets** (`eu_west_http2_reset.svg`, `auth_error_screenshot.svg`, `MM-TABLE-01`).
  4. Reproduce and fix the **`ERR_AUTH_4012` vs `ERR_AUTH_4013` Semantic Cache Collision**!
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Hunt down a "ghost workaround" leaking from an un-tombstoned cache.
