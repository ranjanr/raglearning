# Week 3 Reading Digest: RAG Evaluation & Failure Analysis

---

### 1. Seven Failure Points When Engineering a Retrieval Augmented Generation System
- **Authors:** Scott Barnett et al. (ICSE / CAIN 2024)
- **Core Finding:** Empirical taxonomy of real-world RAG failures across indexing, retrieval, reranking, and generation — demonstrating that fixing the *wrong* stage wastes engineering cycles.
- **Production Takeaway:** Every weekly eval sprint should categorize failures into FP1–FP7 before writing a single line of optimization code.

### 2. RAGAS: Automated Evaluation of Retrieval Augmented Generation
- **Authors:** Shahul Es et al. (EACL 2024)
- **Core Finding:** Introduced reference-free RAG evaluation decomposing quality into **Faithfulness**, **Answer Relevance**, and **Context Precision/Recall** via claim decomposition.
- **Production Takeaway:** Decomposing an answer into atomic claims and checking each claim against retrieved chunks catches subtle half-hallucinations that holistic 1–5 scores miss.

### 3. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena (and JudgeBench 2024–2025)
- **Authors:** Lianmin Zheng et al. (NeurIPS 2023) & Tan et al. (JudgeBench)
- **Core Finding:** Quantified position bias, verbosity bias, and self-enhancement bias in LLM judges — and showed how binary rubric checklists + position swapping dramatically improve human agreement.
- **Production Takeaway:** Never deploy an uncalibrated LLM judge in CI; measure Cohen's $\kappa$ on 25+ human-annotated edge cases first.

### 4. ARES: An Automated Evaluation Framework for RAG Systems
- **Authors:** Jon Saad-Falcon et al. (Stanford, NAACL 2024)
- **Core Finding:** Uses small human-labeled validation sets + Prediction-Powered Inference (PPI) to produce statistically valid confidence intervals around LLM-judge estimates.
- **Production Takeaway:** Small curated human golden sets (50–100 hard tickets) + statistical calibration beat massive unverified synthetic eval sets every time.

### 5. Evaluating Verifiability in Generative Search Engines (ALCE)
- **Authors:** Tianyu Gao et al. (Princeton, EMNLP 2023)
- **Core Finding:** Showed that even fluent, high-scoring LLMs frequently attach fabricated or non-supporting citations, motivating explicit **Citation Recall** and **Citation Precision** metrics.
- **Production Takeaway:** Always assert `citation_precision == 1.0` against actually retrieved doc IDs in automated regression suites.
