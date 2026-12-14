# Week 1 Reading Digest: Foundations of Retrieval-Aware LLMs

Curated landmark papers and 2025–2026 engineering studies — with pragmatic production takeaways.

---

### 1. Lost in the Middle: How Language Models Use Long Contexts
- **Authors:** Nelson F. Liu et al. (Stanford / UC Berkeley, TACL 2024)
- **Core Finding:** Transformer LLMs exhibit a strong U-shaped performance curve: accuracy is highest when relevant evidence appears at the very beginning or very end of the prompt, and drops sharply when buried in the middle.
- **Production Takeaway:** Putting your highest-ranked reranked chunks at the **start and end** of the context block (or keeping top-K tight, e.g., 3–6 chunks) measurably improves faithfulness compared to dumping 30 chunks into a long prompt.

### 2. Context Rot: Measuring How Increasing Input Tokens Impacts LLM Performance
- **Source:** Chroma Research & 2025–2026 Long-Context Reliability Benchmarks (NoLiMa / RULER / Context Rot studies)
- **Core Finding:** Needle-in-a-haystack benchmarks overstate long-context reliability because they use out-of-distribution needles with zero distractors. When realistic semantic distractors and near-miss documents are present (like legacy v3 vs. v4 docs), effective reasoning accuracy degrades well before the advertised context limit.
- **Production Takeaway:** Treat retrieval as **precision noise-reduction**, not merely a workaround for small context windows.

### 3. Don't Do RAG: When Cache-Augmented Generation (CAG) Is All You Need
- **Authors:** Chan et al. (2025)
- **Core Finding:** For bounded, static knowledge bases that fit comfortably inside a model's context window, preloading the entire corpus into the KV-cache eliminates retrieval errors and simplifies the architecture.
- **Production Takeaway:** Great baseline for small (<50K–100K token) public docs! Immediately recognize its hard limits: multi-tenant ACL isolation, high document churn, and large corpora still demand RAG.

### 4. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks
- **Authors:** Patrick Lewis et al. (Meta AI, NeurIPS 2020)
- **Core Finding:** The original RAG paper formalizing the separation of **parametric memory** (pre-trained seq2seq weights) and **non-parametric memory** (updatable dense document index) so facts can be updated, inspected, and attributed without retraining.
- **Production Takeaway:** Every enterprise compliance requirement (right-to-be-forgotten, tenant isolation, hotfix updates, verifiable citations) flows directly from keeping volatile facts non-parametric.

### 5. Prompt Caching Mechanics (Anthropic / OpenAI / Gemini Technical Docs)
- **Core Concept:** Prefix-based KV-cache reuse across API calls cuts input cost by 75%–90% and drastically reduces Time-To-First-Token (TTFT) — *only if the prefix is byte-identical across calls*.
- **Production Takeaway:** Always place **static instructions + tool schemas + unchanging examples FIRST** in your prompt, and dynamic per-ticket retrieved chunks + user query **LAST**. Reversing that order destroys your prompt cache hit rate!
