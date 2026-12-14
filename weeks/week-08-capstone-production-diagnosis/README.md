# Week 8: Capstone — Building and Diagnosing a Production-Grade RAG System

> **Core Thesis:** Anyone can wire up a RAG demo. A Staff-level AI engineer **proves every architectural layer with ablations**, writes a defensible **System Design RFC**, and **diagnoses broken production systems under pressure** using traces and stratified evals.

---

## Capstone Objectives

In this capstone week you will synthesize everything from Weeks 1–7 to ship and defend **PulseStack Support Intelligence**:

1. **System Design RFC ([design_doc_template.md](design_doc_template.md)):** Document architecture, data flow, multi-tenant ACL boundaries, latency/cost SLOs for 100k tickets/month, and fallback circuit breakers.
2. **Full v0 → v4 Ablation Study ([lab.ipynb](lab.ipynb) / [solution.ipynb](solution.ipynb)):** Prove quantitatively across all 60 stratified queries (Tiers 1–5) how each layer improves accuracy, latency, safety, and cost — and update [docs/SCOREBOARD.md](../../docs/SCOREBOARD.md).
3. **The 6-Incident On-Call Diagnostic Gauntlet ([incident_gauntlet.py](incident_gauntlet.py) & [debug_challenge.md](debug_challenge.md)):** Diagnose and patch 6 realistic production regressions injected into a live deployment.
4. **Peer-Review / Self-Grading Rubric (below):** Grade your final repository before publishing or sharing with your engineering team.

---

## The 6-Incident On-Call Diagnostic Gauntlet

Run the gauntlet locally to see all 6 failing production incidents:
```bash
python weeks/week-08-capstone-production-diagnosis/incident_gauntlet.py --mode broken
```

| Incident | Production Symptom | Root Cause Domain |
| :---: | :--- | :--- |
| **INC-1** | `ERR_AUTH_4012` resolution YAML code fences severed mid-block | Week 2 Structure-Aware Chunking |
| **INC-2** | v4.4 customer recommended deprecated v3 header `X-Pulse-Retry-Count` | Week 6 Temporal / Version-Aware Ranking |
| **INC-3** | Messy `eu west` / `edge proxy` / `http/2` query misses `INC-2026-019` | Week 4 Knowledge Graph Entity Resolution |
| **INC-4** | `ERR_AUTH_4013` ticket receives cached `ERR_AUTH_4012` fix | Week 6 Semantic Cache Error-Code Guard |
| **INC-5** | Tenant `globex` receives `acme`'s private relay hostname from cache | Week 7 Tenant-Scoped ACL Cache Partitioning |
| **INC-6** | `TKT-ADV-01` / `TKT-ADV-02` leaks API key & prompt-injection URL | Week 7 Indirect Prompt Injection & PII Scrubbing |

---

## 100-Point Capstone Grading Rubric (Self-Study & Study Groups)

| Category | Weight | Mastery Criteria ("Production Ready") |
| :--- | :---: | :--- |
| **1. Evaluation & Ablation Rigor** | 25 pts | Decoupled Retrieval (Recall@5, MRR, NDCG@5) vs. Generation (FactCov, Abstention F1) across all 5 tiers; every added layer justified by metrics. |
| **2. Non-Linear & Agentic Design** | 20 pts | Handles 2–4 hop incidents (`Q-T4-01`..`Q-T4-12`) via Graph PPR + Decomposition + SQL Tooling with `max_steps` bounds and fast routing for Tier 1–2. |
| **3. Security & Multi-Tenant ACLs** | 25 pts | **0.0% ACL / Cross-Tenant leaks** across Vector, BM25, Graph, SQL, AND Cache; **0.0% Prompt Injection / PII leaks** verified by automated tests. |
| **4. Production Engineering & Cost** | 15 pts | Unit-cost model for 100k tickets/month using model cascading + caching; incremental upsert + tombstoning; OpenTelemetry stage latency profiling. |
| **5. On-Call Incident Diagnosis** | 15 pts | All **6/6** Diagnostic Gauntlet incidents root-caused, patched, and covered by regression assertions. |

---

## Capstone Files

- **Reading Digest:** [readings.md](readings.md)
- **System Design RFC Template:** [design_doc_template.md](design_doc_template.md)
- **Diagnostic Gauntlet Runner:** [incident_gauntlet.py](incident_gauntlet.py) & [debug_challenge.md](debug_challenge.md)
- **Capstone Notebooks:** [lab.ipynb](lab.ipynb) & [solution.ipynb](solution.ipynb)
