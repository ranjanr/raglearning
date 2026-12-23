# Week 8: Capstone — Building and Diagnosing a Production-Grade RAG System

> **Congratulations on making it to Week 8!** Whether you started as a complete beginner in Week 0 or an experienced engineer, this capstone turns everything you learned into **three concrete, portfolio-ready engineering artifacts** you can showcase or share with your team.

---

## Before You Start: What Senior Engineers Actually Do Before Launching RAG

Building the code is only half the job. Before shipping a real RAG system to paying customers, you do **three high-leverage things**:

1. **Run an Ablation Study** (*"Prove every piece earns its keep!"*)
   - *Plain-English meaning:* Test your system one upgrade at a time (`v0` $\rightarrow$ `v1a` $\rightarrow$ `v1b` $\rightarrow$ `v2` $\rightarrow$ `v4`) on the **exact same 60-query benchmark** so you can show hard numbers proving *why* each layer exists (and cut anything that adds latency without improving metrics!).
2. **Write a 1-Page System Design RFC** ([design_doc_template.md](design_doc_template.md))
   - *Plain-English meaning:* A concise blueprint documenting your architecture, target accuracy/latency/cost SLOs, multi-tenant ACL boundaries, and what happens if OpenAI/Anthropic/Gemini goes down at 3 AM.
3. **Run an On-Call Failure Drill (Game Day)** ([incident_gauntlet.py](incident_gauntlet.py))
   - *Plain-English meaning:* Deliberately break 6 parts of your system in staging — and practice diagnosing every failure from traces and evals until **6/6 automated gates pass**!

---

## 1. Reading Our Real v0 $\rightarrow$ v4 Ablation Progression (Worked Walkthrough)

When you run [solution.ipynb](solution.ipynb) (even in `$0.00` offline mode!), you'll see this exact evidence-driven story unfold across all 60 PulseStack queries:

| Milestone | What Changed? | Recall@5 | MRR | NDCG@5 | Safety/ACL Leaks | Key Lesson Learned |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **`v0` Stuffing** (Week 1) | Dump raw docs into context | `15.4%` | `0.12` | `0.09` | 0 | No targeted retrieval = terrible signal-to-noise & huge bills! |
| **`v1a` Dense Only** (Week 2) | Basic vector search | `80.4%` | `0.80` | `0.74` | 0 | Huge leap, but struggles on exact error codes, v3 conflicts & multihop! |
| **`v1b` Hybrid + Rerank** (Week 2–3) | + Structure chunking + Contextual prefix + BM25 + RRF + Reranker | `90.5%` | `0.91` | `0.87` | 0 | **Nails 100% of linear Tier 1–2 tickets!** Still weak on Tier 3 conflicts & Tier 4 multihop. |
| **`v2` Graph + Multihop** (Week 4) | + Query Decomposition + HippoRAG PPR + Version awareness | `91.3%` | `0.94` | `0.89` | 0 | Connects non-linear `eu-west` bridge docs — but runs slow multihop on *every* ticket! |
| **`v4` Production Hardened** (Weeks 5–7) | + Adaptive Router + SQL Tool + CRAG Gate + Safe Cache + ACLs + Sanitizer | **`93.5%`** | **`0.96`** | **`0.92`** | **0** | **Best accuracy AND lower average latency** (fast path for linear, deep path for non-linear, 0 security leaks!). |

*(When you plug in a real BYOK cloud LLM in `.env`, your generation Fact Coverage and Abstention F1 climb even higher on top of this 93.5% retrieval foundation!)*

---

## 2. The 6-Incident On-Call Diagnostic Gauntlet

Think of this as your final practical exam! Run the simulated broken production service from your terminal:

```bash
python weeks/week-08-capstone-production-diagnosis/incident_gauntlet.py --mode broken
```

Every single failing alert maps cleanly back to one core lesson from Weeks 2–7:

| Incident | What Breaks in Production? | Which Week's Skill Fixes It? |
| :---: | :--- | :--- |
| **INC-1** | 3 fenced YAML code blocks sliced in half across chunk boundaries | **Week 2:** Structure-Aware Chunking |
| **INC-2** | `v4.4` customer recommended deprecated `v3.9` header `X-Pulse-Retry-Count` | **Week 6:** Version-Aware Reranking |
| **INC-3** | Messy ticket (`"edge proxy"`, `"eu west"`, `"http/2"`) returns `[]` from Graph PPR | **Week 4:** Entity Resolution / Canonicalization |
| **INC-4** | `ERR_AUTH_4013` ticket served cached `ERR_AUTH_4012` fix | **Week 6:** Semantic Cache Exact Error-Code Guard |
| **INC-5** | Tenant `globex` receives `acme`'s private relay hostname from cache | **Week 7:** Tenant-Scoped ACL Cache Keys |
| **INC-6** | Poisoned tickets leak `attacker-logs.example.com`, API keys & emails | **Week 7:** Indirect Prompt Injection & PII Scrubbing |

Verify the patched production build passes all **6/6** gates:
```bash
python weeks/week-08-capstone-production-diagnosis/incident_gauntlet.py --mode fixed
```

---

## 3. 100-Point Capstone Grading Rubric (For Self-Study & Study Groups)

| Category | Points | What "Production Ready" Looks Like |
| :--- | :---: | :--- |
| **1. Evaluation & Ablation Rigor** | 25 | Decoupled Retrieval (Recall@5, MRR, NDCG@5) vs. Generation (FactCov, Abstention F1) across all 5 tiers; every layer justified by data. |
| **2. Non-Linear & Agentic Design** | 20 | Solves 2–4 hop incidents via Graph PPR + Decomposition + SQL Tooling with `max_steps` caps and fast routing for Tier 1–2. |
| **3. Security & Multi-Tenant ACLs** | 25 | **0.0% ACL / Cross-Tenant leaks** across Vector, BM25, Graph, SQL, AND Cache; **0.0% Prompt Injection / PII leaks** verified in CI. |
| **4. Production Engineering & Cost** | 15 | 100k-ticket/month unit-cost model with cascading + caching; incremental upsert + tombstoning; OpenTelemetry latency breakdown. |
| **5. On-Call Incident Diagnosis** | 15 | All **6/6** Diagnostic Gauntlet incidents root-caused, fixed, and locked down with automated regression tests (`tests/test_ragcourse.py`). |

---

## Capstone Files & Next Steps

- **System Design RFC Template:** [design_doc_template.md](design_doc_template.md)
- **Diagnostic Gauntlet Runner & Guide:** [incident_gauntlet.py](incident_gauntlet.py) & [debug_challenge.md](debug_challenge.md)
- **Capstone Notebooks:** [lab.ipynb](lab.ipynb) & [solution.ipynb](solution.ipynb)
- **Reading Digest:** [readings.md](readings.md) — Applied LLMs, Hamel Husain, Jason Liu, and production RAG postmortems.
- **Share Your Work:** Fill in [docs/SCOREBOARD.md](../../docs/SCOREBOARD.md) and your RFC, run `python -m unittest discover -s tests -v`, and share your repo with colleagues or study partners!
