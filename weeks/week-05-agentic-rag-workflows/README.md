# Week 5: RAG Architectures and Agentic Workflows

> **New to AI Agents, ReAct, or MCP?** We'll build every single concept from plain English using a hospital triage analogy, a real turn-by-turn agent transcript, and a live runnable MCP tool server!
>
> **Core Thesis:** Don't fire up a slow, expensive 4-step AI agent to answer a simple error-code FAQ — and don't force a complex multi-region outage through one static search. **Route simple tickets fast, investigate complex ones with bounded tools, and always know when to stop.**

---

## Before You Start: The "Hospital Triage Nurse" Analogy

Imagine walking into an Emergency Room where **every** patient — from a scraped knee to a complex heart condition — gets sent straight to a 5-surgeon team for a 2-hour consult. Wait times and bills would explode!

Instead, hospitals use **Triage**:
1. **Simple Linear Ticket (~70% of traffic):** *"Fix `ERR_AUTH_4012`"* $\rightarrow$ **Fast Lane** (1 Hybrid Search + cheap fast LLM, <1s).
2. **Version Conflict Ticket (~15%):** *"Is `mtls_verify` still optional in `v4.4`?"* $\rightarrow$ **Version-Aware Lane** (prioritize `v4.x` release notes & compatibility tables).
3. **Non-Linear Outage (~15%):** *"EU-West webhooks silently drop after upgrading SDK v4.4 with mTLS"* $\rightarrow$ **Specialist Investigation Agent** (uses up to 4 bounded tools: KB Search + Graph PPR + Live SQL Database!).

```mermaid
flowchart TD
    T[Incoming Support Ticket] --> R{"1. Adaptive Triage Router<br/>(Fast classifier)"}
    R -->|"Simple Linear (~70%)"| Fast["Fast Hybrid RAG + Fast Model<br/>1 hop, tiny cost"]
    R -->|"Version Question (~15%)"| Ver["Version-Aware Hybrid +<br/>Active Release Priority"]
    R -->|"Non-Linear Outage (~15%)"| Ag["Bounded Support Agent<br/>(max_steps = 4)"]

    Ag --> T1["Tool 1: Hybrid KB Search"]
    Ag --> T2["Tool 2: Knowledge Graph PPR"]
    Ag --> T3["Tool 3: SQL Compatibility DB"]
    Ag --> T4["Tool 4: Sub-Query Decomposer"]

    Fast --> CRAG{"2. CRAG Quality Check<br/>Do we have real evidence?"}
    Ver --> CRAG
    Ag --> CRAG
    CRAG -->|YES| Gen["Write Grounded, Cited Reply"]
    CRAG -->|NO — Low Confidence| Esc["Stop & Escalate to Tier-2!<br/>(No guessing / No infinite loops)"]
```

---

## 1. Three Modern RAG Patterns Explained Simply

Before jumping to full Agents, understand the three core control-flow upgrades over Week 2's straight-line pipeline:

| Pattern | Plain-English Meaning | Real PulseStack Example |
| :--- | :--- | :--- |
| **Adaptive RAG (Routing)** | Pick the cheapest/fastest pipeline that fits the ticket's difficulty | `ERR_AUTH_4012` uses 1 fast search; `eu-west upgrade drop` triggers full multihop |
| **CRAG (Corrective RAG)** | After searching, **grade** the retrieved docs (`Good` vs `Weak`). If weak $\rightarrow$ try a backup search (Graph/SQL) or **abstain/escalate**! | Customer asks about "Solaris SPARC Kyber-1024" (`Q-T5-01`) $\rightarrow$ CRAG scores `0.0` confidence $\rightarrow$ escalates safely instead of hallucinating! |
| **Self-RAG** | The LLM pauses mid-generation to critique itself: *"Is every claim I just wrote actually backed by the retrieved text?"* | Catches a subtle hallucinated flag before sending the reply |

---

## 2. What Is an "Agentic RAG" Loop? (Worked 4-Step Transcript!)

In plain English, an **AI Agent** is just an LLM given a **toolbox** and a **while-loop** (often called **ReAct** = **Rea**son + **Act**):
- **Thought:** *"What clue am I still missing?"*
- **Action:** Call a tool (`hybrid_kb_search`, `knowledge_graph_ppr`, or `compatibility_sql_lookup`).
- **Observation:** Read the tool's output and decide whether you have enough evidence to answer — or need 1 more step.

### Worked Example: Watching `BoundedSupportAgent` Solve `Q-T4-01` Step-by-Step
**Ticket (from Tenant `acme`):** *"After upgrading PulseSDK from v4.2 to v4.4 on our `eu-west` cluster with mTLS enabled, webhook deliveries started silently dropping."*

- **Step 1 — Action: `hybrid_kb_search("PulseSDK v4.4 eu-west mTLS webhook drop")`**
  - *Observation:* Finds `INC-2026-019` (60s HTTP/2 reset on `mTLS-Terminator-v2`) and `REL-4.4` (`http2_keepalive_sec=120`).
- **Step 2 — Action: `knowledge_graph_ppr(seeds=["PulseSDK", "eu-west", "v4.4", "mtls_verify"])`**
  - *Observation:* Pulls **`ARCH-EDGE-01`** confirming `eu-west` runs `mTLS-Terminator-v2`!
- **Step 3 — Action: `decomposed_multihop_search(...)`**
  - *Observation:* Pulls `MM-DIAG-01` visual flow confirmation.
- **Step 4 — Action: `compatibility_sql_lookup(region="eu-west", version="v4.4", tenant_id="acme")`**
  - *Observation (Exact Structured SQL Facts!):*
    - `regional_components`: `eu-west` $\rightarrow$ `mTLS-Terminator-v2`, `idle_http2_reset_sec = 60`, `sends_goaway = 0`
    - `sdk_versions`: `v4.4` $\rightarrow$ `http2_keepalive_sec = 120`
    - `customer_deployments`: `acme` $\rightarrow$ `primary_region = eu-west`, `sdk_version = v4.4`, `mtls_enabled = 1`
- **CRAG Gate:** Confidence = `0.58` (**Sufficient!**) $\rightarrow$ Stops cleanly at Step 4 and writes an exact, cited root-cause diagnosis!

### Why Mixing Unstructured Search + Structured SQL Is a Superpower
Text search is fuzzy; SQL is exact. Never try to force a vector database to answer *"What exact SDK version and region is Acme Corp currently running?"* Give your agent a parameterized, **ACL-checked SQL tool** (`compatibility.sqlite`) alongside your KB & Graph search!

---

## 3. What Is MCP (Model Context Protocol)? — The "USB-C Analogy"

Before 2025, every time a company wanted to connect their RAG search engine to a Web Chatbot, a Slack Bot, an IDE assistant, and an internal CLI tool, engineers had to rewrite the tool-calling glue code **4 separate times**.

**MCP (Model Context Protocol)** is the open standard ("USB-C for AI tools"):
- You wrap your retrieval & SQL tools **once** in a tiny **MCP Server** (see our runnable [mcp_support_server.py](mcp_support_server.py)):
  1. `search_pulsestack_kb(query, role, tenant_id, product_version)`
  2. `traverse_incident_graph(query, role, tenant_id)`
  3. `lookup_compatibility_db(region, version, tenant_id, caller_role, caller_tenant)`
- Now **any** MCP-compatible AI client (Claude, Cursor, Antigravity, custom Python agents) plugs in automatically and discovers those exact tools + schemas!

---

## 4. Pragmatic Engineering Discipline: Workflow vs. Autonomous Agent

Beginners often make every RAG pipeline an unconstrained autonomous agent — and immediately hit runaway bills and 40-second timeouts!

### The 4 Non-Negotiable Production Agent Guardrails
1. **Hard Step Budget (`max_steps <= 4`):** An unanswerable ticket (`Q-T5-01` Solaris SPARC) must NEVER loop 19 times burning \$1.42!
2. **Cycle Detection:** If Step 2 returns the exact same doc IDs as Step 1, stop immediately — retrying won't magically invent docs!
3. **Deterministic Escalation Fallback:** If `max_steps` runs out with low CRAG confidence, return a structured Tier-2 Escalation Packet listing what tools were already checked.
4. **Propagate `AccessContext` Into EVERY Tool:** Remember to check `caller_tenant == requested_tenant` inside your SQL tool too — otherwise Globex could query Acme's row in `customer_deployments`!

---

## Check Your Understanding (Quick Self-Quiz)

1. **Why shouldn't we send ALL support tickets through the 4-step Agentic RAG path?**
   <details><summary>Show Answer</summary>~70% of support tickets are simple linear lookups (`ERR_AUTH_4012`). Sending them through 4 agent steps multiplies latency and token cost 4x with zero accuracy gain! Adaptive routing preserves fast, cheap median performance.</details>

2. **What happens in an unbounded ReAct loop when a customer asks a question whose answer doesn't exist anywhere in your KB?**
   <details><summary>Show Answer</summary>The agent keeps rewriting queries and retrying until it hits a gateway timeout or burns through its token budget! Always enforce `max_steps`, cycle detection, and a CRAG abstention/escalation exit.</details>

3. **Why is MCP useful for a team building RAG systems?**
   <details><summary>Show Answer</summary>MCP lets you expose your ACL-enforced Hybrid Search, Graph PPR, and SQL tools once via a standard protocol so multiple AI clients (web support portal, Slack triage bot, internal CLI) can reuse the exact same safe backend.</details>

---

## Week 5 Lab, MCP Server, Readings & Debug Challenge

- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. See how `route_support_query` distributes all 60 queries across the 3 lanes.
  2. Trace `BoundedSupportAgent` step-by-step on `Q-T4-01` combining Hybrid KB + Graph PPR + SQL `compatibility.sqlite`.
  3. Watch the CRAG gate cleanly stop on unanswerable `Q-T5-01` (Solaris SPARC) within 3 steps.
  4. Run the local MCP tools in [mcp_support_server.py](mcp_support_server.py) and test **SQL tenant isolation** (`acme` allowed, `globex` snooping on `acme` blocked!).
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Stop a runaway 19-step, \$1.42 agentic loop.
- **Research Digest:** [readings.md](readings.md) — CRAG, Self-RAG, Adaptive-RAG, ReAct, Anthropic *Building Effective Agents*, and MCP.
