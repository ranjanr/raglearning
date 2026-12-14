# Week 4 Reading Digest: Multihop & Graph-Based Retrieval

---

### 1. HippoRAG: Neurobiologically Inspired Long-Term Memory for LLMs (and HippoRAG 2, 2025)
- **Authors:** Bernal Jiménez Gutiérrez et al. (Ohio State University, NeurIPS 2024 / ICML 2025)
- **Core Finding:** Combining a lightweight knowledge graph with **Personalized PageRank (PPR)** achieves single-step multihop retrieval that matches or beats multi-round iterative LLM retrieval (IRCoT) while cutting query latency and cost by 10x–30x. HippoRAG 2 adds passage-node integration for even stronger recall.
- **Production Takeaway:** The most pragmatic GraphRAG architecture for real-time enterprise support where latency SLOs forbid 4 sequential LLM hops on every ticket.

### 2. From Local to Global: A Graph RAG Approach to Query-Focused Summarization (Microsoft GraphRAG)
- **Authors:** Darren Edge et al. (Microsoft Research, 2024)
- **Core Finding:** Hierarchical Leiden community detection + community summaries unlocks *global sensemaking* queries ("summarize recurring root causes across all incidents") that flat vector top-K structurally cannot answer.
- **Production Takeaway:** Use community-summary GraphRAG for offline executive/SRE trend analytics, not low-latency single-ticket lookups.

### 3. LightRAG: Simple and Fast Retrieval-Augmented Generation
- **Authors:** Zirui Guo et al. (HKU, 2024–2025)
- **Core Finding:** Dual-level (entity-level + concept-level) graph indexing with incremental graph updates achieves strong multihop & global recall at a tiny fraction of Microsoft GraphRAG's indexing tokens.
- **Production Takeaway:** If you need graph retrieval over a fast-changing support KB, incremental update support is non-negotiable.

### 4. Interleaving Retrieval with Chain-of-Thought Reasoning for Knowledge-Intensive Multi-Step Questions (IRCoT)
- **Authors:** Harsh Trivedi et al. (Stony Brook, ACL 2023)
- **Core Finding:** Letting the LLM generate one reasoning sentence at a time and using that intermediate thought to issue the next retrieval query dramatically boosts multi-hop QA accuracy.
- **Production Takeaway:** Ideal fallback for complex Tier-3 escalations where the bridge entity isn't pre-indexed in a knowledge graph — just bound max hops!

### 5. Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE)
- **Authors:** Luyu Gao et al. (CMU, ACL 2023)
- **Core Finding:** Embedding an LLM-generated hypothetical answer bridges vocabulary mismatches between short user queries and detailed docs.
- **Production Takeaway:** Helpful for vague semantic symptoms, but **never use HyDE blindly on exact error-code or version queries** — hallucinated codes poison retrieval!
