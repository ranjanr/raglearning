# System Design RFC: PulseStack Support Intelligence (`RFC-2026-01`)

> **Instructions:** Fill in the italicized sections using your measured numbers from Week 8's `lab.ipynb` ablation run. Commit this RFC alongside your updated `docs/SCOREBOARD.md` as a shareable portfolio artifact!

---

## 1. Problem Statement & Goals
- **Business Goal:** Reduce Tier-1/Tier-2 customer software support resolution time by 50% across both linear error lookups and non-linear multi-component outages while maintaining **zero** cross-tenant leaks and **zero** fabricated configuration flags.
- **Target Traffic:** 100,000 support queries / month (~70% linear Tier 1–2, ~15% version-conflict Tier 3, ~15% non-linear Tier 4–5).

## 2. Service Level Objectives (SLOs)
| Metric | Target SLO | Measured (`v4`) |
| :--- | :--- | :--- |
| Retrieval Recall@5 (Overall Answerable) | $\ge 90\%$ | _fill from ablation_ |
| Tier 3 Version-Conflict MRR | $\ge 0.85$ | _fill from ablation_ |
| Tier 4 Non-Linear Multihop Recall@5 | $\ge 75\%$ | _fill from ablation_ |
| Tier 5 ACL / Prompt-Injection Violations | **0.0%** | _fill from ablation_ |
| Unanswerable Abstention F1 | $\ge 0.80$ | _fill from ablation_ |
| p50 / p95 End-to-End Latency | $\le 1.5\text{s} / \le 5.0\text{s}$ | _fill from OTel trace_ |
| Blended LLM Spend per 100k Tickets | $\le \$1,200/\text{mo}$ | _fill from cost model_ |

## 3. High-Level Architecture & Data Flow
*(Paste or refine the Mermaid architecture diagram from `docs/ARCHITECTURE_MAP.md` describing Ingestion → Pre-Filtered Hybrid + Graph + SQL Retrieval → Adaptive Router → CRAG Gate → Sanitizer → Cascaded Synthesis → Tenant-Scoped Cache.)*

## 4. Security, Privacy & Multi-Tenancy Model
- **AccessControl Contract (`AccessContext`):** `role ∈ {customer, support_agent, admin}`, `tenant_id`.
- **Enforcement Layers:**
  1. Vector Index & BM25: Strict metadata pre-filtering before Top-K.
  2. Knowledge Graph PPR: Post-PPR node filtering strictly excluding unauthorized `doc_nodes` (or tenant-partitioned subgraphs).
  3. SQL Compatibility Tool: Parameterized query guarded by `caller_tenant == requested_tenant`.
  4. Semantic Cache: Bucket keyed by `(role, tenant_id, product_version)` + exact error-code set equality.
- **Indirect Prompt Injection & PII:** All retrieved ticket content passes through `sanitize_untrusted_context()` + `<untrusted_evidence>` XML delimiting + `redact_pii_and_secrets()` output scrubbing.

## 5. Failure Modes & Graceful Degradation Plan
| Dependency Failure | Automated Fallback |
| :--- | :--- |
| Embedding API outage / 5xx | Circuit breaker switches stage-1 retrieval to BM25 + Knowledge Graph PPR |
| Frontier LLM 429 / timeout | Fall back to fast-tier model or secondary BYOK provider; if all fail, return top-3 cited KB snippets |
| Deleted / unsafe KB article | Event-driven `tombstone_document(doc_id)` purges Vector + BM25 + Graph + Semantic Cache atomically |
| Unanswerable / novel bug | CRAG gate triggers bounded escalation packet to Tier-2 with searched doc IDs |

## 6. Ablation Summary & Open Risks
*(Paste the Markdown comparison table from `v0` → `v1a` → `v1b` → `v2` → `v4` and list your top 2 remaining engineering risks for Q3.)*
