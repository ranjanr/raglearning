# Retrieval-Aware LLMs: From Foundations to Production RAG

> **An 8-week, evaluation-first engineering curriculum** for building, diagnosing, and hardening production Retrieval-Augmented Generation (RAG) systems — moving from **linear software support lookups** to **non-linear, multi-component root-cause diagnosis**.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](#quickstart)
[![BYOK](https://img.shields.io/badge/models-BYOK%20(OpenAI%20%7C%20Anthropic%20%7C%20Gemini%20%7C%20Local)-emerald.svg)](#bring-your-own-key-byok-setup)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey.svg)](LICENSE)

---

## Why This Course Exists

Most RAG tutorials stop at *"split a PDF → embed into a vector DB → stuff top-5 chunks into a prompt."* In production software support, that naive architecture breaks down immediately:

- **Exact error codes** (`ERR_AUTH_4012` vs `ERR_AUTH_4013`) get muddled by dense-only embeddings.
- **Deprecated v3 documentation** quietly overrides v4 breaking changes.
- **Non-linear bugs** (e.g., *"EU-West webhooks silently drop after upgrading SDK v4.2 → v4.4 with mTLS"*) span 3–4 separate release notes, architecture specs, and incident postmortems that single-hop search never connects.
- **Enterprise security failures** — cross-tenant ticket leaks, exposed internal Tier-3 runbooks, and indirect prompt injection inside customer log attachments — create P0 security incidents.

This repository is a complete, self-paced, **shareable 8-week course** engineered around **first-principles implementation**, **evaluation before optimization**, and **2025–2026 state-of-the-art research grounded in pragmatic cost/latency trade-offs**.

---

## 8-Week Syllabus (+ Week 0 Beginner Primer)

> **New to LLMs, Embeddings, or Search?** Start with **[Week 0: Plain-English Primer & Glossary](weeks/week-00-prerequisites-primer/README.md)** (15-minute zero-jargon intro). Every week below is written as a progressive tutorial: *Plain-English Intuition & Worked Examples → Intermediate/SOTA Architecture → Hands-On Lab → Debug Challenge*.

| Week | Module | Core Engineering Focus | Support Complexity |
| :---: | :--- | :--- | :--- |
| **0** | [Start Here: Plain-English Primer & Glossary](weeks/week-00-prerequisites-primer/README.md) | LLMs, Tokens, Vectors, RAG ("Open-Book Exam"), Linear vs. Non-Linear Support, Glossary | Zero-prerequisite onboarding |
| **1** | [Foundations of LLMs for Retrieval-Aware Systems](weeks/week-01-llm-foundations/README.md) | Tokenization, Lost in the Middle / Context Rot, KV & Prompt Caching, RAG vs. Long-Context vs. CAG vs. Fine-Tuning | Baseline context-stuffing failure |
| **2** | [Retrieval Foundations: Lookup to Vector Search](weeks/week-02-retrieval-foundations/README.md) | Structure-aware parsing, Contextual Retrieval, BM25 from scratch, Matryoshka & Late Interaction (ColBERT), Hybrid RRF + Cross-Encoder Reranking | **Linear** exact-match & semantic tickets |
| **3** | [Measuring What Matters: Evaluation Before Optimization](weeks/week-03-evaluation/README.md) | Decoupled Retrieval (Recall@K, MRR, NDCG) vs. Generation metrics, Calibrated LLM-as-a-Judge, Abstention F1, 7 Failure Points of RAG | Stratified 60-query benchmark baseline |
| **4** | [Advanced Retrieval: Multihop & Graph-Based Systems](weeks/week-04-multihop-and-graph-rag/README.md) | Query Decomposition, HyDE, IRCoT, Knowledge Graphs, Microsoft GraphRAG, HippoRAG (Personalized PageRank), LightRAG — plus honest indexing cost ablations | **Non-linear** multi-component outages |
| **5** | [RAG Architectures & Agentic Workflows](weeks/week-05-agentic-rag-workflows/README.md) | Adaptive Query Routing, Corrective RAG (CRAG), Self-RAG, Bounded ReAct Agents, Hybrid Unstructured + SQL Tooling, Model Context Protocol (MCP) | Adaptive triage & multi-tool investigation |
| **6** | [Engineering Robust Retrieval-Augmented Systems](weeks/week-06-robust-rag-engineering/README.md) | Incremental sync & tombstoning, Temporal/Version conflict resolution, Multimodal support (diagrams, screenshots, tables / ColPali), Verifiable inline citations, Semantic caching pitfalls | Live messy KBs, stale docs & outage storms |
| **7** | [Designing for Production: Cost, Security & Reliability](weeks/week-07-production-cost-security-reliability/README.md) | Document-level ACL pre-filtering (multi-tenant isolation), Indirect Prompt Injection defense, PII/Secret redaction, Model Cascading, OpenTelemetry tracing & circuit breakers | Multi-tenant enterprise hardening |
| **8** | [Capstone: Building & Diagnosing Production RAG](weeks/week-08-capstone-production-diagnosis/README.md) | System Design RFC, Full v0→v4 Ablation Proof, and the **6-Incident On-Call Diagnostic Gauntlet** | End-to-end production mastery |

Each week contains:
- `README.md` — Deep-dive technical lecture with intuition, math, Mermaid diagrams, and *"When NOT to use this"* tables
- `readings.md` — Curated landmark & 2025–2026 research paper digest with practical production takeaways
- `lab.ipynb` — Hands-on Jupyter lab with `# TODO` exercises, self-check assertions, and live cost telemetry
- `solution.ipynb` — Complete runnable reference solution
- `debug_challenge.md` — Realistic *"Break It / Diagnose It"* support failure scenario

---

## The Running Case Study: PulseStack Support Corpus

Rather than toy examples, all 8 weeks share the **PulseStack** enterprise developer-platform corpus ([data/pulsestack/](data/pulsestack/)):
- **61 interconnected documents**: Public KBs, Release Notes (`v4.0`–`v4.5`), Deprecated `v3.9` KBs, Regional Architecture Specs, Incident Postmortems (`INC-2026-*`), Internal Tier-3 Runbooks (`access:internal`), Multi-Tenant Private Tickets (`acme`, `globex`), Adversarial Indirect Prompt-Injection & PII Tickets, Tombstoned Ghost Articles, and Multimodal SVG Diagrams.
- **Structured Compatibility Database** (`data/pulsestack/compatibility.sqlite`): Real SQLite tables (`sdk_versions`, `regional_components`, `customer_deployments`, `upgrade_paths`) for Week 5 hybrid agentic SQL+RAG workflows.
- **60-Query Stratified Golden Benchmark** (`data/eval/golden_queries.jsonl`):
  - **Tier 1 (12):** Linear Exact-Match (error codes, CLI flags)
  - **Tier 2 (12):** Linear Semantic (plain-English symptoms, zero keyword overlap)
  - **Tier 3 (12):** Temporal & Version Conflicts (`v3.x` vs `v4.x`)
  - **Tier 4 (12):** Non-Linear / Multihop (2–4 document causal chains)
  - **Tier 5 (12):** Unanswerable, Cross-Tenant ACL Isolation & Indirect Prompt Injection

---

## Quickstart

### 1. Clone & Install

Using `uv` (recommended):
```bash
git clone https://github.com/ranjanr/raglearning.git
cd raglearning
uv venv && source .venv/bin/activate
uv pip install -e ".[all]"
```

Or standard `pip`:
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[all]"
```

*(Want minimal installs? Install only the provider you use, e.g. `pip install -e ".[openai,notebooks,dev]"` or `pip install -e ".[anthropic,local,notebooks,dev]"`.)*

### 2. Bring Your Own Key (BYOK) Setup

Copy `.env.example` to `.env` and add **at least one** API key:
```bash
cp .env.example .env
```
`ragcourse` automatically detects whichever key is configured (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or local `OLLAMA_BASE_URL`).

**Zero-cost offline dry-run mode:** If no API keys are set (or `RAGCOURSE_PROVIDER=mock`), all core algorithms, corpus loaders, evaluation metrics, security tests, and notebooks still run deterministically at **\$0.00** using local hash embeddings and an extractive offline mock LLM!

#### Estimated Total Course API Spend (BYOK)
Running every notebook across all 8 weeks with a real cloud LLM costs roughly **\$1.50 – \$4.50 total** (thanks to built-in model cascading and cost telemetry in `ragcourse.CostTracker`), compared to \$5,600 for an executive certificate.

### 3. Verify Your Environment
```bash
pytest -v
```

### 4. Launch Labs
```bash
jupyter lab
```
Start with [Week 1](weeks/week-01-llm-foundations/README.md) and log your weekly benchmark numbers in [docs/SCOREBOARD.md](docs/SCOREBOARD.md)!

---

## Repository Layout

```text
RAGlearning/
├── README.md
├── pyproject.toml
├── .env.example
├── docs/
│   ├── ARCHITECTURE_MAP.md    # Visual system evolution (Week 1 → Week 8)
│   └── SCOREBOARD.md          # Living ablation scoreboard across Tiers 1–5
├── data/
│   ├── generate_corpus.py     # Reproducible PulseStack corpus & benchmark builder
│   ├── pulsestack/            # 61 docs, SQLite compatibility DB, multimodal SVGs
│   └── eval/                  # 60 stratified golden queries
├── src/ragcourse/             # Reusable, cleanly typed Python RAG engineering package
├── weeks/                     # 8 self-contained weekly modules (lectures, readings, labs, solutions, debug challenges)
└── tests/                     # Automated test suite for algorithms, ACL security, prompt injection & capstone
```
