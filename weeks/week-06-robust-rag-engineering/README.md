# Week 6: Engineering Robust Retrieval-Augmented Systems

> **New to Data Pipelines, Multimodal AI, or Caching?** No worries — we'll walk through every real-world "messy production" trap using concrete PulseStack examples before diving into production architecture!
>
> **Core Thesis:** Tutorial RAG runs on a frozen folder of clean text files. **Real support RAG** runs on living docs that change hourly, contradict older versions, include screenshots & tables, and get hammered by 500 identical tickets during an outage!

---

## Before You Start: The "Living Library" Analogy

Imagine running a busy technical library where:
- **Every hour**, authors publish new hotfix pages and **recall unsafe old pages**.
- **Two editions** (`v3.9` and `v4.4`) sit on the shelf saying *opposite* things about the same config flag.
- Customers hand you **screenshots** of error consoles instead of clean text.
- During a big outage, **500 people line up** asking slight variations of the exact same question!

Week 6 teaches the **5 engineering pillars** that keep a living RAG system accurate and rock-solid.

---

## 1. Incremental Updates & Tombstoning (Killing "Zombie Chunks" & "Ghost Docs")

### Worked Example A: The "Zombie Chunk" Bug
Suppose `KB-AUTH-01` originally had **5 chunks** (`#0, #1, #2, #3, #4`). Today an engineer edits and shortens it to **3 chunks** (`#0, #1, #2`).
- If your update script only overwrites `#0, #1, #2` without deleting old chunks first, **old stale chunks `#3` and `#4` stay alive inside your vector DB forever!**
- **The Production Rule:** Always perform an **atomic upsert** (`delete all chunks where doc_id == X` $\rightarrow$ `insert new chunks for doc_id == X`) and hash content (`SHA-256`) so unchanged docs skip re-embedding completely.

### Worked Example B: Full-Stack Tombstoning (`KB-TOMBSTONED-01`)
Suppose PulseStack Security **deletes** a dangerous 2023 workaround article (`KB-TOMBSTONED-01`: *"set `disable_webhook_signature_check: true`"*).
If you only delete it from your CMS, it keeps haunting customers as a **"ghost doc"** unless you purge it across **ALL FOUR layers atomically**:

```mermaid
flowchart LR
    Del["CMS Delete Event:<br/>KB-TOMBSTONED-01"] --> V["1. Vector Index<br/>(tombstone_doc)"]
    Del --> B["2. BM25 Index<br/>(remove terms)"]
    Del --> G["3. Knowledge Graph<br/>(remove doc node)"]
    Del --> C["4. Semantic Cache<br/>(invalidate_doc)"]
```

*(Intermediate Tip — **Zero-Downtime Embedding Migrations**: Vectors from `text-embedding-3-small` and `bge-small` live in completely incompatible coordinate spaces! Never mix them in one index. Always build a new shadow index, test it on your Week 3 benchmark, then flip the pointer atomically.)*

---

## 2. Handling Version & Temporal Conflicts (Fixing Tier 3!)

Look at what happens in our corpus when a `v4.4` customer asks:
> *"Which HTTP header tells us how many times a webhook delivery was attempted?"*

Two real documents match:
1. `KB-LEGACY-V3-01` (2024, `deprecated_in: "v4.1"`): *"Read the `X-Pulse-Retry-Count` header."* (Very detailed, direct wording!)
2. `REL-4.2` (2025, active `v4.x`): *"`X-Pulse-Retry-Count` is deprecated and replaced by `Pulse-Delivery-Attempt`."* (Short bullet in a changelog!)

Because `KB-LEGACY-V3-01` has longer, cleaner prose, naive search often ranks it **#1** — tricking the LLM into giving broken v3 advice to a v4 customer!

### The 3-Step Fix (Proven in Lab Exercise 1!)
1. **Store Temporal Metadata on Every Doc:** `product_version`, `effective_date`, `deprecated_in`, `superseded_by`.
2. **Version-Aware Reranking:** When a customer is on `v4.x`, down-rank chunks with `deprecated_in != None` (`-0.35`) and boost active `v4.x` release notes & compatibility tables (`+0.12`). *(In our benchmark, this alone jumped Tier 3 MRR from **0.71 $\rightarrow$ 0.92** and Recall@5 from **87.5% $\rightarrow$ 95.8%**!)*
3. **Conflict-Aware System Prompt:** Tell the LLM explicitly: *"When v3.x and v4.x docs disagree, follow active v4.x release notes for v4.x customers and explicitly call out the deprecation."*

---

## 3. Multimodal Support RAG: Screenshots, Diagrams & Dense Tables

Real support tickets include console screenshots (`data/pulsestack/multimodal/auth_error_screenshot.svg`), flow diagrams (`eu_west_http2_reset.svg`), and compatibility matrices (`MM-TABLE-01`). How do you search *images*?

### Two Main Approaches Explained Simply

| Approach | Plain-English How It Works | Best For |
| :--- | :--- | :--- |
| **1. VLM-to-Text Extraction** *(Used in our lab)* | At index time, show the screenshot/diagram to a Vision LLM (GPT-4.1 / Claude / Gemini) and ask it to write structured Markdown capturing every error code (`ERR_AUTH_4013`), label (`mTLS-Terminator-v2`), and arrow — then index that text into BM25 + Vector + Graph! | Software support! Keeps exact error codes searchable by BM25 and links diagrams into your Knowledge Graph. Keep the original image path in metadata if you want to show it at answer time. |
| **2. Vision-Native Retrieval (ColPali — 2025 SOTA)** | Skip OCR/text extraction completely! Slice every PDF page or screenshot into an image grid, embed every visual patch directly with a Vision-Language Model, and match queries via ColBERT MaxSim. | Visually messy scanned PDFs, financial slide decks, multi-column layouts where OCR breaks! |

---

## 4. Verifiable Citations & Calibrated Abstention

Support engineers don't blindly copy-paste AI replies to paying enterprise customers — they verify them in 5 seconds!
1. **Inline Citations:** Require `[DOC-ID]` right next to every factual claim (e.g., *"Set `clock_skew_leeway_sec: 60` [KB-AUTH-01]"*).
2. **Automated Citation Verification (`citation_precision`):** Before returning an answer to the user, run a fast 1-millisecond regex check confirming **100% of cited `[DOC-ID]` tags actually appeared in the retrieved context** — catching hallucinated citations (`[KB-FAKE-99]`) deterministically!

---

## 5. Semantic Caching — And the Infamous Error-Code Collision Bug!

During a regional outage, 500 customers ask slightly different phrasings of the same question:
- Customer 1: *"How do we troubleshoot `ERR_AUTH_4012` on our Okta SSO login?"*
- Customer 2: *"Troubleshoot `ERR_AUTH_4012` on Okta SSO login"*

A **Semantic Cache** embeds each question. If Customer 2's question has cosine similarity $\ge 0.90$ to Customer 1's cached question, it returns the saved answer in **~2ms for `$0.00`**!

### Worked Example: How a Naive Semantic Cache Breaks Production!
Now Customer 3 asks:
- Customer 3: *"How do we troubleshoot **`ERR_AUTH_4013`** on our Okta SSO login?"*

Look at the two sentences — **98% of the words are identical!** Their embedding similarity is **>0.94**!
- A **naive semantic cache** says *"0.94 $\ge$ 0.90 — CACHE HIT!"* and hands Customer 3 the `ERR_AUTH_4012` clock-skew fix (`clock_skew_leeway_sec: 60`), which **does NOT fix `ERR_AUTH_4013`** (an OIDC `aud` claim mismatch)!
- **Our Production Fix (`TenantScopedSemanticCache`):**
  1. **Exact Error-Code Guard:** Extract all error codes (`ERR_AUTH_4012` vs `ERR_AUTH_4013`) and **forbid** a cache hit unless the exact error-code sets match!
  2. **Tenant & Version Partitioning:** Key cache buckets by `(role, tenant_id, product_version)` (tested heavily in Week 7!).
  3. **Document Invalidation:** Delete cached entries whenever their backing `doc_id` is updated or tombstoned!

---

## Check Your Understanding (Quick Self-Quiz)

1. **You edited a KB article from 6 chunks down to 3 chunks and only ran `upsert()` for the 3 new chunk IDs. What subtle bug did you just introduce?**
   <details><summary>Show Answer</summary>The Zombie Chunk bug! Old chunks #3, #4, and #5 remain in the vector index serving outdated text. Always delete all existing chunks for `doc_id` before inserting the updated chunks.</details>

2. **Why can a standard cosine-similarity Semantic Cache be dangerous in software support?**
   <details><summary>Show Answer</summary>Two tickets differing by only one digit (`ERR_AUTH_4012` vs `ERR_AUTH_4013`, or `v3.9` vs `v4.4`) have >0.92 cosine similarity, causing false-positive cache collisions that serve the wrong fix! Always pair semantic similarity with exact identifier & version guards.</details>

3. **When is VLM-to-Text extraction better than pure ColPali visual retrieval for support screenshots?**
   <details><summary>Show Answer</summary>When you need exact lexical BM25 matching on error codes (`ERR_AUTH_4013`) and entity nodes inside your Knowledge Graph (`mTLS-Terminator-v2`), plus lower query-time latency and storage cost.</details>

---

## Week 6 Lab, Readings & Debug Challenge

- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Measure the exact jump on Tier 3 Version Conflicts (`MRR 0.71 → 0.92`) with version-aware reranking.
  2. Run **Incremental Upsert** of a brand-new hotfix (`KB-HOTFIX-999`) AND **Full-Stack Tombstoning** of unsafe `KB-TOMBSTONED-01`.
  3. Inspect PulseStack's multimodal SVGs & compatibility table and assert **100% Citation Precision**.
  4. Trigger and then fix the **`ERR_AUTH_4012` vs `ERR_AUTH_4013` Semantic Cache Collision**!
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Hunt down a "ghost workaround" leaking out of an un-tombstoned cache.
- **Research Digest:** [readings.md](readings.md) — ColPali (ICLR 2025), ALCE, Knowledge Conflicts Survey, and Semantic Caching pitfalls.
