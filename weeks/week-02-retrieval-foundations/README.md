# Week 2: Retrieval Foundations — From Basic Lookup to Vector Search

> **New to Embeddings or Search?** Make sure you read the 2D Map analogy in [Week 0: Plain-English Primer](../week-00-prerequisites-primer/README.md) first!
>
> **Core Thesis:** If your search engine hands the LLM the wrong paragraph, even the smartest model on earth will fail. In real software support, **70% of RAG accuracy comes from clean chunking, Hybrid Search (Keyword + Vector), and Reranking**.

---

## Before You Start: The 4-Stage Retrieval Pipeline at a Glance

Think of searching 10,000 support articles like hiring for a specialized job:
1. **Chunking (Indexing prep):** Slice long manuals into clean, self-contained cards *without* cutting code blocks in half.
2. **Stage 1 — Fast Wide Search (Keyword BM25 + Vector Search):** Quickly pull the top 20 candidate cards in ~5 milliseconds.
3. **Fusion (RRF):** Fairly merge the Keyword top-20 and Vector top-20 into one shortlist.
4. **Stage 2 — Careful Reranking (Cross-Encoder):** Have a slower, sharper judge carefully re-read the top 15 shortlist and pick the **best 5 cards** to hand to the LLM!

```mermaid
flowchart LR
    Q[Customer Ticket] --> B["Keyword Search (BM25)<br/>Great on exact codes"]
    Q --> V["Vector Search (Embeddings)<br/>Great on paraphrased meaning"]
    B --> RRF["Merge Lists (RRF)<br/>1 / (60 + rank)"]
    V --> RRF
    RRF --> CE["Reranker (Cross-Encoder)<br/>Carefully re-reads top 15"]
    CE --> Top5["Top 5 Best Chunks<br/>→ Send to LLM"]
```

---

## 1. Chunking: How You Slice Documents Makes or Breaks RAG

Why can't we just embed an entire 20-page manual as one vector?
- A 20-page manual covers 15 different topics (Auth, Billing, Webhooks, CLI). Averaging all 15 topics into **one** vector produces a blurry "average meaning" that matches nothing well!
- Plus, pasting five 20-page manuals into the LLM wastes tokens and triggers Context Rot (Week 1).

So we slice documents into smaller **chunks** (~300–900 characters). **Here is the #1 beginner mistake:**

### Worked Example: Naive Fixed-Size Splitting vs. Structure-Aware + Contextual Chunking

Look at `KB-AUTH-01`:
```markdown
## Symptom
Login fails with ERR_AUTH_4012 (clock skew > 30s).

## Resolution
Increase leeway in auth.yaml:
```yaml
auth_gateway:
  clock_skew_leeway_sec: 60
```
```

- **Bad Chunker (Naive `text[0:100]`, `text[100:200]`):**
  - *Chunk 1:* `"## Symptom\nLogin fails with ERR_AUTH_4012..."` (Has the error code, **missing the fix!**)
  - *Chunk 2:* `"auth_gateway:\n  clock_skew_leeway_sec: 60"` (Has the fix, **missing the error code!** Search can't tell *which* error this YAML fixes!)
- **Good Chunker (Structure-Aware + Anthropic's Contextual Retrieval):**
  - Keeps headings + code fences + Markdown tables **intact** (never splits inside ```` ``` ````!).
  - Prepends a 1-line **Contextual Prefix** to every chunk *before* indexing:
    > `[Context: KB-AUTH-01 | Troubleshooting ERR_AUTH_4012 | Component: AuthGateway | Status: Active (v4.4) | Error codes: ERR_AUTH_4012]`
  - Now even if a document is 10 pages long, **every single chunk knows its document title, version, deprecation status, and error codes!**

### Modern Chunking Menu (Intermediate Reference)
| Strategy | Plain-English Idea | Best For |
| :--- | :--- | :--- |
| **Structure-Aware** | Split on Markdown headings; keep code blocks & tables atomic | Technical KBs, runbooks, release notes |
| **Parent-Child** | Search small 300-char child chunks for precision, but hand the LLM the full parent section | Long troubleshooting guides where context around the fix matters |
| **Contextual Retrieval** | Prepend a 1–2 sentence situating header to each chunk before BM25 + vector indexing | Eliminating "orphan chunks" (cut retrieval failures by 49% in Anthropic's study!) |
| **Late Chunking (Jina)** | Embed the whole doc first with a long-context encoder, then average token vectors per chunk | Resolving pronouns ("it", "this flag") without extra LLM indexing cost |

---

## 2. Keyword Search: Okapi BM25 Explained Simply (With Hand Calculation!)

**BM25** is the gold-standard keyword search algorithm used in Elasticsearch, OpenSearch, and modern hybrid RAG. You don't need to fear its formula — it is just **three common-sense rules** multiplied together:

1. **Rare words matter more (`IDF` — Inverse Document Frequency):** If the word `"error"` appears in all 60 PulseStack docs, matching `"error"` tells us nothing. If `"ERR_AUTH_4012"` appears in only **1** doc, matching it is a huge signal!
2. **Diminishing returns (`k1 ≈ 1.5` — Term Frequency Saturation):** Seeing `"ERR_AUTH_4012"` 3 times in a doc is better than 1 time, but seeing it 50 times shouldn't score 50x higher (prevents keyword stuffing).
3. **Length fairness (`b ≈ 0.75` — Length Normalization):** A short 100-word KB focused solely on `ERR_AUTH_4012` beats a 10,000-word changelog that mentions it once in passing.

$$\text{BM25}(q, d) = \sum_{t \in q} \text{IDF}(t) \cdot \frac{f(t, d) \cdot (k_1 + 1)}{f(t, d) + k_1 \cdot \left(1 - b + b \cdot \frac{|d|}{\text{avgdl}}\right)}$$

### Tiny Worked Example: Why Exact Tokenization Matters!
Suppose a customer asks: `"Fix ERR_AUTH_4012"`.
- A naive regex splitting on punctuation turns `ERR_AUTH_4012` into `["err", "auth", "4012"]` — partially matching `ERR_AUTH_4013` too!
- Our support-aware tokenizer (`tokenize_support_text`) keeps `"err_auth_4012"` intact as a single high-IDF token, giving `KB-AUTH-01` a massive, unambiguous #1 score!

*(Intermediate SOTA Note: **SPLADE** is a neural sparse model that automatically adds related synonyms into a BM25-style inverted index.)*

---

## 3. Vector Search: Embeddings, Cosine Similarity, Matryoshka & ANN

### How Cosine Similarity Works (Tiny Hand Example)
Suppose an embedding model maps text into 3 concept dimensions: `[Auth, Webhooks, Clock/Time]`.
- Query *"Users kicked out of SSO login due to time drift"*: $\mathbf{q} = [0.7, 0.0, 0.7]$ (length $\approx 1.0$)
- Doc A (`KB-AUTH-01` Clock Skew): $\mathbf{a} = [0.7, 0.0, 0.7]$
- Doc B (`KB-WH-01` Webhook HMAC): $\mathbf{b} = [0.0, 1.0, 0.0]$

For unit-length vectors (length = 1), **Cosine Similarity is just the Dot Product** (multiply matching positions and add them up):
- $\cos(\mathbf{q}, \mathbf{a}) = (0.7 \times 0.7) + (0.0 \times 0.0) + (0.7 \times 0.7) = 0.49 + 0.49 = \mathbf{0.98}$ (Strong semantic match!)
- $\cos(\mathbf{q}, \mathbf{b}) = (0.7 \times 0.0) + (0.0 \times 1.0) + (0.7 \times 0.0) = \mathbf{0.00}$ (Unrelated!)

### Where Dense Vectors Shine — And Where They Struggle
- **Where Vectors WIN (Tier 2 Semantic):** Customer asks *"Our Python worker steadily eats RAM until Kubernetes kills it"* while `KB-SDK-01` says *"OOMKill from unclosed AsyncPulseClient sessions"*. Zero exact words match, yet vectors nail it!
- **Where Vectors STRUGGLE (Tier 1 Exact Codes):** `ERR_AUTH_4012` and `ERR_AUTH_4013` live right next to each other in vector space because both are Okta HTTP 401 JWT errors. Dense-only search frequently swaps them!

### Intermediate & 2025–2026 SOTA Vector Concepts (Plain-English Guide)
1. **Matryoshka Embeddings (MRL — Named after Russian Nesting Dolls!):**
   - Normally an OpenAI embedding has 1,536 numbers. Matryoshka training packs the **most important meaning into the first 256 numbers**, and finer details into the rest.
   - Just like keeping the largest nesting doll, slicing 1,536 $\rightarrow$ 256 numbers (and re-normalizing) cuts vector DB RAM by **6x** while keeping ~95% of search accuracy!
2. **Late Interaction (ColBERT / MaxSim):**
   - Normal embeddings squish a whole paragraph into **1 vector** (losing fine details). ColBERT keeps **1 small vector per word** and matches each query word against its single best-matching document word (`MaxSim`). Much sharper precision, larger disk footprint.
3. **ANN Indexes (HNSW & Quantization — How Search Scales to 10 Million Docs):**
   - Checking cosine similarity against 500 chunks takes <1ms. Checking 10 million chunks one-by-one would take seconds!
   - **HNSW** builds an "express highway + local streets" graph of vectors: start on the top express layer to jump near the right neighborhood in 5 hops, then walk local streets to find the exact nearest neighbors in ~5ms!
   - **Quantization (int8 / 1-bit binary)** rounds floats like `0.7182934` to small integers, cutting RAM 4x–32x.

---

## 4. Merging Keyword + Vector With RRF & Adding a Cross-Encoder Reranker

### Why Can't We Just Add BM25 + Vector Scores?
BM25 scores look like `18.4` or `42.1`. Cosine scores are always between `-1.0` and `1.0`. Adding `18.4 + 0.85` lets BM25 completely drown out Vector Search!

### Worked Example: Reciprocal Rank Fusion (RRF) by Hand!
Instead of raw scores, **RRF** only looks at each document's **rank position** (`1st`, `2nd`, `3rd`) using the tiny formula $\frac{1}{60 + \text{rank}}$:

| Document | BM25 Rank | Vector Rank | RRF Score Calculation | Final Rank |
| :--- | :---: | :---: | :--- | :---: |
| **`KB-AUTH-02`** (`ERR_AUTH_4013`) | **#1** | **#2** | $\frac{1}{61} + \frac{1}{62} = 0.01639 + 0.01613 = \mathbf{0.03252}$ | **#1 (Winner!)** |
| **`KB-AUTH-01`** (`ERR_AUTH_4012`) | #8 | **#1** | $\frac{1}{68} + \frac{1}{61} = 0.01471 + 0.01639 = 0.03110$ | #2 |
| **`KB-WH-01`** (Unrelated) | #15 | #20 | $\frac{1}{75} + \frac{1}{80} = 0.02583$ | #3 |

Look at the magic: `KB-AUTH-02` ranked strongly in **both** systems and cleanly jumped to #1 — with zero messy score tuning!

### Stage 2: Bi-Encoder vs. Cross-Encoder Reranker (Analogy)
- **Bi-Encoder (Stage 1 Vector Search):** Reads the question in Room A and writes a summary vector; reads the document in Room B and writes a summary vector. They **never look at each other directly**. Super fast (millions of docs/sec), slightly blurry.
- **Cross-Encoder (Stage 2 Reranker):** Puts the question and ONE candidate chunk **side-by-side on the same desk** and reads every word together (`[Question] + [Chunk]`) to output an exact relevance score. Too slow for 1,000,000 docs, but takes only ~30ms on the top 15 candidates — giving huge precision gains!

---

## Check Your Understanding (Quick Self-Quiz)

1. **A customer types `"Getting ERR_AUTH_4013 on Okta"` and your dense-only vector search returns `KB-AUTH-01` (`ERR_AUTH_4012`) at #1. What is the fastest, highest-ROI fix?**
   <details><summary>Show Answer</summary>Add BM25 lexical search + merge with RRF (Hybrid Search)! BM25 gives huge IDF weight to exact token `ERR_AUTH_4013` while dense vectors still protect you on paraphrased queries.</details>

2. **Why does RRF use `1 / (60 + rank)` instead of adding raw BM25 + Cosine scores?**
   <details><summary>Show Answer</summary>BM25 scores are unbounded (0 to 50+) while cosine similarities are in [-1, 1]. Using ranks makes fusion scale-independent and parameter-free.</details>

3. **Why don't we run a Cross-Encoder directly across all 100,000 chunks in our database?**
   <details><summary>Show Answer</summary>Cross-encoders must run a full neural forward pass for every `(query, chunk)` pair at query time — 100,000 pairs would take minutes! Using fast Hybrid Search to narrow 100,000 → 15 candidates first gives us both speed and accuracy.</details>

---

## Week 2 Lab, Readings & Debug Challenge

- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Audit broken code fences in fixed-size vs. structure-aware + contextual chunks.
  2. Benchmark BM25-only vs. Dense-only vs. Hybrid RRF + Reranker on Tier 1 (exact codes) and Tier 2 (semantic symptoms).
  3. Test **Matryoshka truncation** (256d → 128d → 64d → 32d) comparing RAM savings vs. recall.
  4. Implement **RRF** from scratch and assert it matches `ragcourse.retrieval.rrf_fuse`.
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Fix a broken chunker & dense-only retriever swapping `ERR_AUTH_4012` and `ERR_AUTH_4013`.
- **Research Digest:** [readings.md](readings.md) — Contextual Retrieval, Matryoshka (MRL), Cormack et al. (RRF), ColBERTv2, and Late Chunking.
