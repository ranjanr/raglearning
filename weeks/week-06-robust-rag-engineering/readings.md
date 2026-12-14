# Week 6 Reading Digest: Robust Production RAG Engineering

---

### 1. ColPali: Efficient Document Retrieval with Vision Language Models
- **Authors:** Manuel Faysse et al. (Illuin Technology / CentraleSupélec, ICLR 2025)
- **Core Finding:** Replaces brittle PDF OCR + layout-detection pipelines by encoding document page screenshots directly into multi-vector patch representations via a VLM and scoring with ColBERT MaxSim.
- **Production Takeaway:** Game-changer for visually dense PDFs, diagrams, and charts; pair with lexical OCR metadata when exact error-code matching is also required.

### 2. Enabling Large Language Models to Generate Text with Citations (ALCE)
- **Authors:** Tianyu Gao et al. (Princeton, EMNLP 2023)
- **Core Finding:** Demonstrates that explicit citation prompting + post-hoc verification markedly improves factual verifiability, while naive generation frequently cites irrelevant or fabricated sources.
- **Production Takeaway:** Treat citation validation as a deterministic post-processing check, not just a polite prompt suggestion.

### 3. Knowledge Conflicts for LLMs: A Survey
- **Authors:** Rongwu Xu et al. (EMNLP 2024)
- **Core Finding:** Categorizes context-memory conflicts (parametric vs. retrieved) and inter-context conflicts (stale v3 vs. fresh v4 docs), showing that LLMs often default to older parametric priors or higher-positioned stale chunks unless temporal metadata and conflict instructions are explicit.
- **Production Takeaway:** Version-scoped retrieval + deprecation metadata tagging is far more reliable than hoping the LLM notices a small date stamp.

### 4. GPTCache & Semantic Caching Failure Modes in Technical Domains
- **Source:** Zilliz / GPTCache & Production LLM Gateway Postmortems (2024–2026)
- **Core Finding:** High embedding similarity does NOT imply semantic equivalence when single-token identifiers (error codes, version numbers, SKUs, negation words) differ.
- **Production Takeaway:** Always combine semantic similarity thresholds ($\ge 0.92$) with **deterministic entity/identifier & tenant-ACL key guards** plus document-linked cache invalidation.
