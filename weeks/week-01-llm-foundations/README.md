# Week 1: Foundations of LLMs for Retrieval-Aware Systems

> **Core Thesis:** Before building a single vector index, you must understand how LLMs actually attend to, pay for, and fail on external context — and know *when you don't even need RAG*.

---

## Learning Objectives

By the end of Week 1, you will be able to:
1. Quantify **tokenization inflation** on software support artifacts (error codes, stack traces, JSON/YAML logs).
2. Explain **KV-cache scaling**, **Prompt Prefix Caching**, **Lost in the Middle**, and **Context Rot** — and measure context-position sensitivity experimentally.
3. Apply a rigorous, quantitative decision framework choosing between **Long-Context Stuffing**, **Cache-Augmented Generation (CAG)**, **RAG**, and **Fine-Tuning**.
4. Design deterministic **Structured Outputs** for support ticket triage (extracting component, version, severity, and error codes).

---

## 1. Parametric vs. Non-Parametric Memory

An LLM stores knowledge in two fundamentally different places:

| Dimension | Parametric Memory (Model Weights / Fine-Tuning) | Non-Parametric Memory (Retrieved Context / External Store) |
| :--- | :--- | :--- |
| **Update latency** | Hours to weeks (retraining / LoRA / eval cycle) | **Seconds** (upsert/tombstone a KB doc) |
| **Access control (ACLs)** | Impossible to isolate per tenant inside shared weights | **Exact** (document-level pre-filtering per tenant/role) |
| **Verifiability / Citations** | Cannot reliably point to exact source lines | **Exact** inline citations (`[KB-AUTH-01]`) |
| **Hallucination control** | Smooths over rare error codes (`ERR_AUTH_4012` ↔ `4013`) | Grounded directly in verbatim source text |
| **Best suited for** | Teaching *style, domain reasoning format, tool-use syntax* | Teaching *volatile facts, release notes, private tickets, runbooks* |

> **Pragmatic Rule of Thumb:** Fine-tune to change **how the model behaves**; use retrieval to change **what the model knows**.

---

## 2. Tokenization Gotchas on Software Support Artifacts

BPE (Byte-Pair Encoding) tokenizers are trained heavily on natural prose. Enterprise software support tickets are *not* natural prose:
- Verbatim error codes like `ERR_AUTH_4012` often split into 4–6 subword tokens (`ERR`, `_`, `AUTH`, `_`, `40`, `12`).
- UUIDs (`9f8a7b6c-5d4e-3f2a-1b0c-9d8e7f6a5b4c`), minified JSON payloads, and Java/Python stack traces consume **2x–3.5x more tokens per character** than English prose.
- **Why this matters for RAG:** Chunk sizes measured in *characters* wildly misestimate token budgets on log-heavy tickets, and subword splitting explains why pure dense embeddings blur `ERR_AUTH_4012` and `ERR_AUTH_4013` together (which we will prove experimentally in Week 2!).

---

## 3. Long Context Reality: KV-Cache, Lost in the Middle & Context Rot

Modern frontier models advertise 200K–2M token context windows. A common executive question in 2026 is: **"Why build RAG at all? Just stuff the whole knowledge base into the prompt!"**

Three physical & empirical realities answer that question:

```mermaid
flowchart LR
    A[Raw 60KB Support KB<br/>~18,000 tokens] --> B[Prefill Compute &<br/>KV-Cache Memory]
    B --> C{Where is the<br/>right fact?}
    C -->|Start / End| D[High Attention Recall]
    C -->|Buried in Middle +<br/>Conflicting v3 Doc| E[Context Rot &<br/>Version Confusion]
    B --> F[Latency & Unit Cost<br/>TTFT + Per-Ticket Spend]
```

1. **Lost in the Middle (Liu et al.) & Context Rot (2025–2026 benchmarks):**
   - Even when a model scores 99% on simple single-needle retrieval ("find the secret passcode"), accuracy degrades steeply under **semantic distractors** and **conflicting facts** — exactly what happens in PulseStack when a deprecated `v3.9` KB (`X-Pulse-Retry-Count`) sits alongside a `v4.2` release note (`Pulse-Delivery-Attempt`).
   - Retrieval acts as an **attention denoiser**: giving the LLM 1,500 tokens of clean, relevant evidence consistently beats giving it 80,000 tokens of mostly irrelevant docs with 3 subtle traps.
2. **KV-Cache & Prompt Prefix Caching Economics:**
   - Transformer decoding caches Key/Value tensors for every prompt token. If your static prefix (system prompt + static corpus) is **identical across requests**, cloud providers discount cached input tokens by **75%–90%** and slash Time-To-First-Token (TTFT).
   - This enables **CAG (Cache-Augmented Generation)** for *small, static, single-tenant* corpora (<50K–100K tokens).
   - **When CAG breaks:** As soon as you have multi-tenant ACLs (each customer sees different private tickets → cache prefix breaks!), frequently updated KBs/tickets, or >150K tokens of total knowledge, you need **RAG**.
3. **Unit Economics Math (Example: 100,000 support tickets/month):**
   - *Naive Uncached Context Stuffing* (40K input tokens @ \$2.50/1M): **\$10,000/month** just for input prefill!
   - *Targeted Hybrid RAG* (2.5K input tokens + fast model cascade @ \$0.40/1M): **\$100/month** — a **100x cost reduction** with *higher* accuracy and *lower* latency.

---

## 4. Architecture Decision Matrix: When NOT to Build RAG

| Strategy | Use When | Avoid When |
| :--- | :--- | :--- |
| **Long-Context Stuffing (No Cache)** | One-off ad-hoc analysis of a single customer log bundle or RFC | High-QPS support workflows; corpora > 50K tokens; tight latency SLOs |
| **CAG (Prompt-Cached Full Corpus)** | Static, shared corpus < 100K tokens, zero per-tenant ACL variation, infrequent edits | Multi-tenant private tickets; live ticket/incident streams; large enterprise KBs |
| **RAG (Retrieval-Augmented Generation)** | Large/growing KB, multi-tenant ACLs, strict citations, low latency & unit cost | Tiny 5-page FAQ where prompt caching is trivial and exact |
| **Fine-Tuning + RAG** | You need specialized triage tone/JSON schemas *plus* live factual grounding | Trying to memorize ephemeral hotfixes or customer data into weights |

---

## 5. Structured Outputs: The Glue of Retrieval-Aware Systems

Before retrieving *anything*, modern RAG systems use **structured LLM outputs** (JSON Schema / Pydantic) to turn messy customer prose into typed triage objects:
- `component` (`AuthGateway`, `WebhookDispatcher`, `EdgeProxy`, ...)
- `product_version` (`v4.4`)
- `region` (`eu-west`)
- `error_codes` (`["ERR_AUTH_4012"]`)
- `severity` (`P1` | `P2` | `P3`)

Those structured fields power **metadata pre-filtering** (Week 2), **knowledge graph seed extraction** (Week 4), **SQL compatibility lookups** (Week 5), and **version-conflict resolution** (Week 6).

---

## Week 1 Lab & Challenge

- **Reading Digest:** [readings.md](readings.md)
- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Configure `ragcourse.LLMClient` and inspect live token/cost tracking.
  2. Measure tokenization overhead across prose, stack traces, JSON, and error codes.
  3. Run a **Position & Conflict Haystack Experiment** on the PulseStack corpus (front vs. middle vs. end placement with a conflicting v3 distractor).
  4. Compare unit economics: Context Stuffing vs. CAG vs. Targeted RAG at 100,000 tickets/month.
  5. Build a typed Support Triage extractor returning structured JSON.
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Diagnose why a "stuff the whole KB" prototype failed silently in staging.
