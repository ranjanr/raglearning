# Week 7 Reading Digest: Production Cost, Security & Reliability

---

### 1. Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection
- **Authors:** Kai Greshake et al. (AISec / CCS Workshop 2023)
- **Core Finding:** Formalized Indirect Prompt Injection — demonstrating how attacker-controlled external data ingested into retrieval stores can hijack downstream LLM behavior, exfiltrate secrets, and poison recommendations.
- **Production Takeaway:** Every retrieved support ticket, user log, or external webpage must be treated as **untrusted user input** requiring sanitization, delimiter isolation, and strict least-privilege ACLs.

### 2. OWASP Top 10 for Large Language Model Applications (2025 Edition)
- **Source:** OWASP Foundation
- **Core Focus:** `LLM01` (Prompt Injection), `LLM02` (Sensitive Information Disclosure), `LLM06` (Excessive Agency), and `LLM08` (Vector & Embedding Weaknesses — specifically cross-tenant leakage and embedding inversion).
- **Production Takeaway:** Use OWASP LLM01/02/08 as your mandatory pre-launch security review checklist for any enterprise RAG deployment.

### 3. FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance
- **Authors:** Lingjiao Chen, Matei Zaharia, James Zou (Stanford, 2023–2024)
- **Core Finding:** **LLM Cascading** (trying a cheap fast model first and escalating only low-confidence or complex queries to frontier models) cuts API spend by up to 70%–90% while matching or exceeding single-frontier accuracy.
- **Production Takeaway:** Directly motivates our Adaptive Triage Router (`fast` tier for linear Tier 1–2 tickets, `strong` tier for Tier 3–4 conflicts & multihop).

### 4. Enterprise Access-Control (ReBAC / Pre-Filtered Vector Search) Architecture Notes
- **Source:** Qdrant / Vespa / OpenFGA Production Engineering Guides (2024–2026)
- **Core Finding:** Post-filtering vector search violates Top-K recall guarantees and creates timing/empty-result side channels; payload-indexed pre-filtering (e.g., HNSW with tenant/ACL filterable payload indexes) maintains both strict security and sub-20ms latency.
- **Production Takeaway:** Push ACL predicates as far down into the storage & cache layers as physically possible.
