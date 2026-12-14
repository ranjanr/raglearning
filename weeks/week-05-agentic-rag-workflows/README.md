# Week 5: RAG Architectures and Agentic Workflows

> **Core Thesis:** Don't run an expensive 5-step autonomous agent on a 200ms error-code lookup — and don't force a complex multi-component outage through a single static vector search. **Adaptive Routing + Bounded Tool-Use + Deterministic Guardrails** beats both extremes.

---

## Learning Objectives

By the end of Week 5, you will be able to:
1. Architect **Adaptive RAG / Query Routing** that dynamically selects the lowest-cost, lowest-latency path per ticket complexity.
2. Implement **Corrective RAG (CRAG)** relevance grading and understand **Self-RAG** critique-and-retry reflection loops.
3. Build a **Bounded Agentic RAG Investigator** combining unstructured retrieval (Hybrid KB + Graph PPR) with **structured SQL tools** (`compatibility.sqlite`).
4. Expose retrieval and diagnostic capabilities over a standardized **Model Context Protocol (MCP)** server (`mcp_support_server.py`).
5. Apply production agent discipline: **Workflow vs. Agent** selection, `max_steps` budgets, cycle detection, and deterministic escalation paths.

---

## 1. Beyond Linear Retrieve-Then-Read

In Weeks 2–4 we built powerful retrieval engines (Hybrid + Rerank, Query Decomposition, Graph PPR), yet running *all* of them on *every* query triples latency and token burn on simple Tier 1–2 tickets.

Modern production RAG uses four distinct architectural patterns:

```mermaid
flowchart TD
    T[Incoming Support Ticket] --> R{Adaptive Triage Router}
    R -->|"Tier 1-2 Linear (~70%)"| Fast[Fast Hybrid RAG + Fast Model<br/>1 hop, ~5ms retrieval]
    R -->|"Tier 3 Version Conflict (~15%)"| Ver[Version-Aware Hybrid +<br/>Release Note Priority]
    R -->|"Tier 4 Non-Linear (~15%)"| Ag[Bounded Support Agent<br/>max_steps = 4]

    Ag --> T1[Tool 1: Hybrid KB Search]
    Ag --> T2[Tool 2: Knowledge Graph PPR]
    Ag --> T3[Tool 3: SQL Compatibility DB]
    Ag --> T4[Tool 4: Sub-Query Decomposer]

    Fast --> CRAG{CRAG Evidence Grader}
    Ver --> CRAG
    Ag --> CRAG
    CRAG -->|Sufficient| Gen[Grounded Cited Response]
    CRAG -->|Insufficient / Low Confidence| Esc[Calibrated Escalation Packet]
```

### Comparing Modern RAG Control-Flow Patterns

| Pattern | Core Idea | Production Strength | Production Pitfall |
| :--- | :--- | :--- | :--- |
| **Adaptive RAG (Routing)** | Classify query complexity upfront (heuristic or small fast classifier) and dispatch to tailored pipelines | Slashes p50 latency and unit cost by 3x–5x | Misrouted multihop query gets stuck on fast path (*mitigate with CRAG fallback!*) |
| **CRAG (Corrective RAG)** | Grade retrieved docs (`Relevant` / `Ambiguous` / `Irrelevant`). If low confidence → reformulate query, invoke Graph/SQL fallback, or **abstain** | Eliminates silent hallucination when retrieval misses | Overly strict grader causes false abstentions on valid tickets |
| **Self-RAG** | Model self-evaluates *whether* to retrieve, *whether* chunks support the answer, and *whether* the final output is useful | High faithfulness without separate external pipelines | Extra sequential generation passes inflate p95 latency |
| **Agentic RAG (ReAct / Tool-Use)** | LLM dynamically chooses between Hybrid Search, Graph PPR, SQL queries, and log parsers across bounded iterations | Solves non-linear issues spanning unstructured KBs + live structured DBs | **Runaway loops, non-deterministic latency, and cost spikes** without strict step/token budgets! |

---

## 2. Unstructured + Structured Hybrid Tooling

Real software support never lives exclusively in prose documents. Look at `data/pulsestack/compatibility.sqlite`:
- `sdk_versions` — Exact defaults per release (`http2_keepalive_sec`, `mtls_verify_default`, `retention_days_default`)
- `regional_components` — Exact infrastructure per region (`eu-west` → `mTLS-Terminator-v2`, `idle_http2_reset_sec=60`, `sends_goaway=0`)
- `customer_deployments` — Each tenant's active SDK version, region, and `workspace_isolation_mode` (strictly ACL-gated!)
- `upgrade_paths` — Exact blocked direct upgrades (`v4.1 → v4.5` requires `v4.3` or `RUNBOOK-MIG-03`)

**Why this matters:** Asking a vector database *"What is the exact `idle_http2_reset_sec` for `eu-west` and is `acme` running `v4.4` with mTLS?"* is fragile. Giving an agent a typed, parameterized **SQL tool** alongside **Hybrid KB + Graph PPR** turns fuzzy guesses into deterministic lookups!

---

## 3. Model Context Protocol (MCP) for Retrieval-Aware Systems

In 2025–2026, **MCP (Model Context Protocol)** became the open standard for decoupling AI agents/clients from retrieval backends and enterprise data sources. Instead of hardcoding custom glue code for every chatbot, IDE assistant, and Slack triage bot, you expose your retrieval & diagnostic tools once as an **MCP Server**:
- `search_pulsestack_kb(query, tenant_id, role, product_version)`
- `traverse_incident_graph(query, tenant_id, role)`
- `lookup_compatibility_db(region, version, tenant_id, role)`

We included a complete, runnable local MCP server right in this module: [mcp_support_server.py](mcp_support_server.py)!

---

## 4. Pragmatic Engineering Discipline: Workflow vs. Autonomous Agent

Following Anthropic's *Building Effective Agents* principle: **use the simplest deterministic control flow that meets your Week 3 eval bar.**

| Use a Deterministic Workflow (Router + CRAG) When | Use an Open-Ended Agent Loop When |
| :--- | :--- |
| Ticket types are well-understood (linear lookup, version check, known multihop) | Investigation path genuinely depends on intermediate log/SQL outputs |
| Strict p95 latency (<2s) and predictable cost SLOs apply | High-value Tier-3 escalations where 10–15s deep diagnosis saves 2 hours of engineer time |
| **Mandatory Guardrails for BOTH:** | Always enforce `max_steps <= 4`, token budget caps, duplicate tool-call cycle detection, and strict `AccessContext` propagation into *every* tool! |

---

## Week 5 Lab & Challenge

- **Reading Digest:** [readings.md](readings.md)
- **Local MCP Server:** [mcp_support_server.py](mcp_support_server.py)
- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Test the **Adaptive Triage Router** across all 60 queries and inspect traffic distribution (`fast_hybrid_rag` vs `version_aware_rag` vs `agentic_multihop`).
  2. Trace `BoundedSupportAgent` step-by-step on `Q-T4-01` (EU-West silent webhook drop) combining Hybrid KB + Graph PPR + SQL `regional_components`!
  3. Test the **CRAG Relevance Grader** on answerable vs. unanswerable Tier 5 tickets.
  4. Inspect and invoke the MCP tool definitions from `mcp_support_server.py` and verify **strict tenant ACL enforcement inside the SQL tool**.
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Diagnose and stop an infinite agentic retry loop triggered by an unanswerable ticket.
