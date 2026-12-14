# Week 4: Advanced Retrieval — Multihop and Graph-Based Systems

> **Core Thesis:** Flat single-hop retrieval solves *linear* support tickets (`ERR_AUTH_4012` → `KB-AUTH-01`). **Non-linear software incidents** span 2–4 disconnected documents whose bridges are *shared infrastructure entities*, not lexical similarity.

---

## Learning Objectives

By the end of Week 4, you will be able to:
1. Diagnose why single-hop Hybrid RAG collapses on **Tier 4 Non-Linear Support Issues** (e.g., `Q-T4-01` Recall@5 = 25%).
2. Implement **Query Transformation & Decomposition** (HyDE, Step-Back, Multi-Query, Sub-Query Decomposition) and **IRCoT** (Interleaving Retrieval with Chain-of-Thought).
3. Architect and compare the three leading Graph-RAG paradigms: **Microsoft GraphRAG**, **HippoRAG (Personalized PageRank)**, and **LightRAG**.
4. Solve **Entity Resolution / Canonicalization** pitfalls and evaluate the *honest indexing-cost vs. accuracy trade-off* of GraphRAG vs. simpler multihop approaches.

---

## 1. Why Single-Hop Search Fails Non-Linear Software Support

Consider `Q-T4-01`:
> *"After upgrading PulseSDK from v4.2 to v4.4 on our eu-west cluster with mTLS enabled, webhook deliveries started silently dropping with zero error logs."*

No single document contains all the query terms AND the full causal chain:

```mermaid
flowchart LR
    Q["Customer Ticket:<br/>SDK v4.4 + eu-west + mTLS +<br/>Webhooks silently drop"]
    H1["Hop 1: REL-4.4<br/>SDK v4.4 enables HTTP/2<br/>http2_keepalive_sec=120"]
    H2["Hop 2: ARCH-EDGE-01<br/>eu-west runs legacy<br/>mTLS-Terminator-v2"]
    H3["Hop 3: INC-2026-019<br/>mTLS-Terminator-v2 resets idle<br/>HTTP/2 at 60s w/o GOAWAY<br/>Fix: keepalive=45 or http1_1"]

    Q -. "mentions v4.4" .-> H1
    Q -. "mentions eu-west & mTLS" .-> H2
    H1 -- "shares HTTP/2 keepalive" --> H3
    H2 -- "shares mTLS-Terminator-v2" --> H3
```

Notice the **bridge entity** (`mTLS-Terminator-v2`) NEVER appears in the customer's ticket! A customer doesn't know which internal terminator version runs in `eu-west`. Single-hop vector search cannot jump across that missing bridge.

---

## 2. Query Transformation & Iterative Multihop Retrieval

Before building a knowledge graph, always test lighter-weight query-side upgrades:

| Technique | Mechanism | Support Sweet Spot | Cost / Latency Risk |
| :--- | :--- | :--- | :--- |
| **Query Rewriting** | Normalize conversational ticket ("it keeps kicking people out") into search terms | Noisy chat / Slack tickets | 1 fast LLM call (~200ms) |
| **HyDE (Hypothetical Document Embeddings)** | Ask LLM to hallucinate an idealized KB snippet, then embed that snippet | Bridging vocabulary gap between user symptoms & technical docs | **Dangerous on exact error codes** (LLM may invent wrong code!) |
| **Step-Back Prompting** | Ask a broader architectural question alongside the specific symptom | Discovering regional defaults / shared dependencies | Extra retrieval call |
| **Query Decomposition** | Split compound ticket into 2–4 atomic sub-queries (`v4.4 release notes`, `eu-west EdgeProxy`, `webhook drop postmortem`) and RRF-fuse | Multi-symptom tickets spanning releases + regions | 2x–4x retrieval calls (parallelizable!) |
| **IRCoT (Iterative Retrieve-Read)** | Alternate: retrieve → reason 1 step → identify missing bridge (`mTLS-Terminator-v2`) → retrieve again | Deep open-ended Tier-3 root-cause hunts | Sequential LLM latency (2–4 rounds) |

---

## 3. Graph-Based RAG: Comparing the 2024–2026 Architectures

When relationships between entities (`Service ↔ Region ↔ Release ↔ Error ↔ Incident`) recur across thousands of tickets, encoding them explicitly into a **Knowledge Graph** unlocks fast multihop retrieval.

### Paradigm A: Microsoft GraphRAG (Community Summaries)
- Extracts entities & relationships via LLM → runs **Leiden hierarchical community detection** → pre-summarizes every community.
- **Global Search** (Map-Reduce over community summaries) excels at **corpus-wide sensemaking** (*"What are the top 5 systemic reliability risks across all 2026 EU-West incidents?"*).
- **Pragmatic Catch:** Expensive indexing (many LLM calls per doc), costly incremental updates when KBs change daily, and overkill for local single-ticket lookup.

### Paradigm B: HippoRAG / HippoRAG 2 (Personalized PageRank over KG) — *Our Lab Pick!*
- Inspired by human hippocampal memory indexing: builds a lightweight **Entity ↔ Document + Entity ↔ Entity** graph.
- At query time: extracts seed entities from the ticket (`PulseSDK`, `v4.4`, `eu-west`, `mtls_verify`, `WebhookDispatcher`) and runs **Personalized PageRank (PPR)**:

$$\mathbf{p}^{(t+1)} = \alpha \mathbf{s} + (1 - \alpha) \mathbf{M}^\top \mathbf{p}^{(t)}$$

  where $\mathbf{s}$ is the uniform restart vector over seed entities, $\mathbf{M}$ is the row-normalized adjacency matrix, and $\alpha \in [0.15, 0.30]$ is the teleport/restart probability.
- **Why engineers love HippoRAG:** Discovers 2-to-4-hop bridge documents (`REL-4.4` → `ARCH-EDGE-01` → `INC-2026-019`) in **<5 milliseconds with ZERO extra LLM calls at query time** — and respects document-level ACLs cleanly!

### Paradigm C: LightRAG (Dual-Level Graph Retrieval)
- Indexes both **low-level** (specific entity/relation pairs) and **high-level** (broad thematic keywords) into vector stores alongside a lightweight graph, offering far lower indexing cost and easier incremental inserts than Microsoft GraphRAG.

---

## 4. The Hidden Killer of GraphRAG: Entity Resolution

If Document A writes `"Edge Proxy"`, Document B writes `"edge-proxy"`, and Document C writes `"EdgeProxy v4"`, a naive extractor creates **three disconnected nodes** — completely severing the multihop bridge!

**Pragmatic Engineering Rules for Knowledge Graphs:**
1. **Canonicalize aggressively** using a domain ontology/alias map (`Service`, `Region`, `ErrorCode`, `Version`) + embedding similarity clustering for unknown aliases.
2. **Always fuse Graph + Hybrid Vector/BM25 via RRF.** Pure GraphRAG hurts linear exact-match queries; **Hybrid + Graph PPR** gives you the best of both worlds!
3. **Measure Indexing ROI:** Only pay LLM triple-extraction costs if structured metadata + Query Decomposition cannot hit your Tier 4 SLO.

---

## Week 4 Lab & Challenge

- **Reading Digest:** [readings.md](readings.md)
- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Inspect why `v1b_hybrid_rerank` misses hidden bridge docs on `Q-T4-01`.
  2. Build the PulseStack **Support Knowledge Graph** and run **HippoRAG-style Personalized PageRank** from scratch — watching `INC-2026-019`, `ARCH-EDGE-01`, and `REL-4.4` surface together in <5ms!
  3. Run a **4-way Ablation on Tier 4 Multihop Queries**: Hybrid Only vs. Query Decomposition vs. Graph PPR Only vs. **Fused Hybrid + Decomposition + Graph PPR** (comparing Recall@5, MRR, and latency).
  4. Implement a 2-hop **IRCoT** loop and compare its latency/token cost against single-pass HippoRAG PPR.
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Fix entity fragmentation breaking multihop retrieval during an `eu-west` outage.
