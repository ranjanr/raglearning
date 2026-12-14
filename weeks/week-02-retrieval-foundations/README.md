# Week 2: Retrieval Foundations — From Basic Lookup to Vector Search

> **Core Thesis:** Garbage in, garbage out. In software support, 70% of RAG quality gains come from **structure-aware parsing, contextual chunking, hybrid BM25 + dense retrieval, and cross-encoder reranking** — not clever prompting.

---

## Learning Objectives

By the end of Week 2, you will be able to:
1. Build **structure-aware chunkers** that never tear apart stack traces, YAML configs, or Markdown tables — and implement **Anthropic-style Contextual Retrieval**.
2. Implement **Okapi BM25** from scratch and prove why lexical search crushes pure dense embeddings on verbatim error codes (`ERR_AUTH_4012`, `ERR_WH_5041`).
3. Explain **bi-encoders**, cosine vs. dot-product similarity, **Matryoshka Representation Learning (MRL)**, **Late Interaction (ColBERT / MaxSim)**, and **ANN indexing** (HNSW, IVF-PQ, quantization).
4. Combine lexical and dense search with **Reciprocal Rank Fusion (RRF)** and upgrade to **two-stage retrieval with Cross-Encoder Reranking**.

---

## 1. Ingestion & Chunking: Where Most RAG Pipelines Quietly Die

Naive fixed-character splitting (`text[i:i+500]`) destroys technical support documentation:
- A symptom heading (`## ERR_AUTH_4012`) lands in Chunk 1 while its YAML fix lands in Chunk 2.
- A Markdown compatibility table splits mid-row, losing column headers.
- A Python snippet loses its imports and enclosing fence.

### Modern Chunking Taxonomy (2025–2026)

| Strategy | How It Works | Best For | Trade-off |
| :--- | :--- | :--- | :--- |
| **Structure-Aware / Markdown** | Splits on headings while keeping fenced code blocks & tables atomic | Technical KBs, runbooks, release notes | Chunk sizes vary; need max-size fallback |
| **Parent-Child (Hierarchical)** | Embed small precise child chunks (~300 tokens), return the full parent section/doc | Precision matching without losing surrounding resolution steps | Slightly larger LLM context tokens |
| **Contextual Retrieval (Anthropic)** | Prepend a concise 1–2 sentence situating header (`doc_id`, product version, deprecation status, error codes) to every chunk *before* BM25 & embedding | Eliminating orphan chunks ("Set it to 60" — *what* to 60? *which version*?) | Small one-time indexing cost (free with metadata templating or cheap with fast LLM + prompt caching) |
| **Late Chunking (Jina AI)** | Pass the whole doc through a long-context embedding model first, then mean-pool token embeddings per chunk span | Pronouns & cross-sentence references without LLM indexing cost | Requires a long-context embedding encoder |

---

## 2. Lexical Retrieval: Okapi BM25 From First Principles

Why does a 1990s algorithm still sit at the core of 2026 state-of-the-art production RAG?

Because dense bi-encoders compress an entire 500-token chunk into a single vector, diluting rare out-of-vocabulary tokens like `ERR_AUTH_4012` vs. `ERR_AUTH_4013`, `scim_pagination_mode`, or `v4.4.2`.

**Okapi BM25** scores a document $d$ for query $q$ as:

$$\text{BM25}(q, d) = \sum_{t \in q} \text{IDF}(t) \cdot \frac{f(t, d) \cdot (k_1 + 1)}{f(t, d) + k_1 \cdot \left(1 - b + b \cdot \frac{|d|}{\text{avgdl}}\right)}$$

- **$\text{IDF}(t)$ (Inverse Document Frequency):** Rare terms (`ERR_WH_5041`) get huge weight; ubiquitous words (`pulsestack`, `error`) get near-zero weight.
- **$k_1 \approx 1.5$ (TF Saturation):** Seeing `ERR_WH_5041` 3 times matters far more than 1 time, but seeing it 50 times doesn't dominate linearly.
- **$b \approx 0.75$ (Length Normalization):** Penalizes bloated documents that match terms merely by being huge.
- **Tokenizer Matters!** Standard whitespace/punctuation tokenizers break `ERR_AUTH_4012` or `/v4/auth/jwks/refresh`. Our `tokenize_support_text()` preserves compound identifiers *and* emits sub-tokens.

*(SOTA Note: **SPLADE** is a learned neural sparse retriever that uses a BERT MLM head to expand documents with related terms while keeping an inverted index — bridging lexical speed and synonym recall.)*

---

## 3. Dense Retrieval, Matryoshka Embeddings, Late Interaction & ANN Indexes

### Bi-Encoders (Single-Vector Dense Search)
A bi-encoder embeds queries $E(q) \in \mathbb{R}^d$ and chunks $E(c) \in \mathbb{R}^d$ independently. For unit-normalized vectors ($\|u\|_2 = \|v\|_2 = 1$), **cosine similarity equals dot product** ($u \cdot v$).
- **Strength:** Captures semantic paraphrasing (*"Users kicked back to login after IdP swaps certs"* ↔ `KB-KV-01: Stale JWKS Cache After Certificate Rotation`) with **zero keyword overlap**!
- **Weakness:** Compresses all token semantics into one vector; misses rare exact error codes.

### Matryoshka Representation Learning (MRL)
Modern embedding models (`text-embedding-3-*`, `nomic-embed`, `jina-embeddings-v3`, `gemini-embedding`) pack the most important semantic dimensions into the **prefix** of the vector. Truncating 1536 dims → 256 dims (then L2 re-normalizing) cuts vector memory and search latency by **6x** while retaining ~95–98% of retrieval accuracy!

### Late Interaction (ColBERT / MaxSim)
Instead of 1 vector per chunk, **ColBERT** stores 1 compressed vector per token and scores relevance via **MaxSim**:

$$\text{MaxSim}(q, d) = \sum_{i \in q} \max_{j \in d} \left( E(q)_i \cdot E(d)_j \right)$$

Each query token finds its *sharpest* matching token in the document — delivering near Cross-Encoder precision at a fraction of the latency (at the cost of larger storage footprint).

### Approximate Nearest Neighbor (ANN) Indexing at Scale
Exact brute-force cosine search is fine up to ~100K chunks (<10ms in RAM). Above ~1M–100M chunks, vector databases (Qdrant, pgvector, Milvus, Pinecone) use:
- **HNSW (Hierarchical Navigable Small World):** Multi-layer proximity graph. Blazing fast recall (>95%), higher RAM footprint.
- **IVF-PQ (Inverted File + Product Quantization):** K-means clustering + vector compression. Lower RAM, tunable recall via `nprobe`.
- **Scalar (int8) & Binary (1-bit) Quantization:** Cuts RAM 4x–32x; best paired with **oversampling + full-precision rescoring**!

---

## 4. Two-Stage Retrieval: Hybrid RRF + Cross-Encoder Reranking

```mermaid
flowchart LR
    Q[Support Ticket] --> B[BM25 Lexical<br/>Top-20]
    Q --> V[Dense Vector<br/>Top-20]
    B --> RRF["Reciprocal Rank Fusion<br/>1 / (60 + rank)"]
    V --> RRF
    RRF --> TopC[Top-15 Candidates]
    TopC --> CE[Cross-Encoder Reranker<br/>Joint Query-Doc Attention]
    CE --> Final[Top-5 High-Precision Chunks]
```

### Why Reciprocal Rank Fusion (RRF)?
BM25 scores are unbounded (e.g., `0.0` to `42.7`) while cosine similarities sit in `[-1, 1]`. Adding raw scores breaks whenever scales drift. **RRF** fuses *ranks* instead of raw scores:

$$\text{RRF}(d) = \sum_{r \in \text{retrievers}} \frac{w_r}{k + \text{rank}_r(d)} \quad (k = 60)$$

### Why Add a Cross-Encoder Reranker?
Bi-encoders never let query tokens and document tokens attend to each other. A **Cross-Encoder** (`bge-reranker-v2-m3`, `ms-marco-MiniLM`, Cohere Rerank, Voyage Rerank) feeds `[CLS] query [SEP] chunk [SEP]` jointly through full cross-attention on only the top 15–30 candidates — giving massive NDCG@5 and MRR jumps for ~20–60ms extra latency.

---

## Pragmatic Engineering Trade-Offs: When NOT to Over-Engineer Retrieval

| Technique | Ship It When | Skip It When |
| :--- | :--- | :--- |
| **Hybrid (BM25 + Dense)** | **Almost always** for software/enterprise data (codes, IDs, SKUs) | Pure creative/literary similarity with zero identifiers |
| **Contextual Retrieval** | Chunks lose product version / component / deprecation context | Short standalone FAQ Q&A pairs already self-contained |
| **Cross-Encoder Reranking** | Top-20 recall is good (>90%) but Top-5 precision/MRR lags | Ultra-strict <50ms total latency budget on simple exact lookups |
| **ColBERT / Late Interaction** | Very high precision needed at million-doc scale without heavy reranking | Small/medium corpora (<500K chunks) where Hybrid + Rerank already hits 95%+ |

---

## Week 2 Lab & Challenge

- **Reading Digest:** [readings.md](readings.md)
- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Compare fixed-size vs. structure-aware vs. contextual chunking on PulseStack KBs (inspecting broken stack traces & tables).
  2. Implement Okapi BM25 and Cosine Vector Search from scratch and test them head-to-head on Tier 1 (exact error codes) vs. Tier 2 (semantic paraphrases).
  3. Experiment with **Matryoshka dimension truncation** (256 → 128 → 64 dims) measuring recall vs. memory savings.
  4. Build **RRF Hybrid Search + Reranking** and observe the jump in Top-5 precision across linear support tickets.
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Fix a production chunker & dense-only search bug splitting `ERR_AUTH_4012` from its YAML fix.
