# Week 2 Reading Digest: Retrieval Foundations & Modern Indexing

---

### 1. Contextual Retrieval
- **Source:** Anthropic Engineering Research (2024)
- **Core Finding:** Prepending a short, document-situating context blurb to every chunk *before* creating both BM25 and dense embeddings reduced retrieval failure rates by **49%** (and **67%** when combined with reranking).
- **Production Takeaway:** In software support, prepending `[doc_id | component | version | deprecation status | error codes]` is cheap (or free via metadata templating) and fixes the single most common chunking bug: orphan resolution steps.

### 2. Matryoshka Representation Learning (MRL)
- **Authors:** Aditya Kusupati et al. (NeurIPS 2022; widely adopted in 2024–2026 embedding APIs)
- **Core Finding:** Training embeddings with multi-granularity nested loss packs coarse semantics into early vector dimensions, letting practitioners dynamically slice 1536-d vectors down to 256-d or 512-d with minimal accuracy loss.
- **Production Takeaway:** Use short MRL dimensions (e.g., 256–512d) for fast stage-1 retrieval and 4x–6x lower vector DB memory bills, then let your reranker recover final precision.

### 3. Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods
- **Authors:** Gordon V. Cormack, Charles L. A. Clarke, Stefan Buettcher (SIGIR 2009)
- **Core Finding:** Parameter-free rank fusion $\sum 1 / (60 + \text{rank})$ robustly merges heterogeneous retrieval systems (BM25 + dense vectors + graph signals) without fragile score calibration.
- **Production Takeaway:** RRF with $k=60$ is the highest-ROI, lowest-maintenance hybrid fusion baseline in production search.

### 4. ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction
- **Authors:** Keshav Santhanam et al. (NAACL 2022)
- **Core Finding:** Token-level late interaction (MaxSim) with residual vector compression achieves cross-encoder-caliber retrieval accuracy while remaining indexable at scale.
- **Production Takeaway:** Know when single-vector embeddings plateau on dense technical queries; ColBERT/ColPali represent the bridge between bi-encoders and cross-encoders.

### 5. Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models
- **Authors:** Michael Günther et al. (Jina AI, 2024–2025)
- **Core Finding:** Applying transformer attention over the full document *before* pooling individual chunk spans preserves anaphora ("it", "this flag", "the v4 default") inside chunk vectors without calling an LLM at index time.
- **Production Takeaway:** A strong zero-LLM-cost alternative to Contextual Retrieval when your embedding model natively supports 8K+ token inputs.
