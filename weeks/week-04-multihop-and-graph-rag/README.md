# Week 4: Advanced Retrieval — Multihop and Graph-Based Systems

> **New to Graphs or Multihop Search?** Start right here — we'll explain Knowledge Graphs and Personalized PageRank from scratch using a detective corkboard analogy and a tiny 4-node worked example!
>
> **Core Thesis:** Week 2's Hybrid Search solves **linear** tickets (1 question $\rightarrow$ 1 doc). Real enterprise software outages are **non-linear** — the answer is split across 3 separate files linked by a hidden component the customer *never even named*.

---

## Before You Start: The "Detective Corkboard" Analogy

In Week 3, our benchmark revealed a glaring blind spot: Week 2's Hybrid Search scored **100%** on simple linear tickets, yet dropped to **25% Recall@5** on `Q-T4-01`:

> **Customer Ticket:** *"After upgrading `PulseSDK` from v4.2 to `v4.4` on our `eu-west` cluster with `mTLS` enabled, webhook deliveries started silently dropping with zero error logs."*

Why did single-hop search fail? Because **no single document contains the full story!** Look at the detective corkboard:

```mermaid
flowchart LR
    Q["Customer Ticket:<br/>SDK v4.4 + eu-west + mTLS +<br/>Webhooks silently drop"]
    H1["Clue 1: REL-4.4<br/>SDK v4.4 turns on HTTP/2<br/>http2_keepalive_sec=120"]
    H2["Clue 2: ARCH-EDGE-01<br/>eu-west still runs legacy<br/>mTLS-Terminator-v2"]
    H3["Clue 3: INC-2026-019<br/>mTLS-Terminator-v2 silently kills<br/>idle HTTP/2 at 60s!<br/>Fix: keepalive=45 or http1_1"]

    Q -. "mentions v4.4" .-> H1
    Q -. "mentions eu-west & mTLS" .-> H2
    H1 -- "bridge: HTTP/2 keepalive" --> H3
    H2 -- "bridge: mTLS-Terminator-v2" --> H3
```

Notice the **missing bridge (`mTLS-Terminator-v2`)**: the customer doesn't know which server version PulseStack runs inside `eu-west`, so they never typed `"mTLS-Terminator-v2"`. Regular search only looks 1 hop away from the words in the ticket — it misses Clue 2 or Clue 3!

---

## 1. Step 1 Before Graphs: Lighter Query-Transformation Tricks

Before jumping straight to a Knowledge Graph, good engineers try simpler **query-side** upgrades first. Here is what each one actually does in plain English:

### Worked Example: Query Decomposition on `Q-T4-01`
Instead of running **1** crowded search with all symptoms mashed together, split the ticket into **3 focused mini-searches** and merge their results with RRF (from Week 2):
1. Mini-search 1: `"PulseStack v4.4 release notes breaking changes default"` $\rightarrow$ finds **`REL-4.4`**!
2. Mini-search 2: `"EdgeProxy regional architecture eu-west mTLS"` $\rightarrow$ finds **`ARCH-EDGE-01`**!
3. Mini-search 3: `"WebhookDispatcher silent drop mTLS postmortem"` $\rightarrow$ finds **`INC-2026-019`**!

### Full Query Transformation Cheat Sheet
| Technique | Plain-English Idea | Great For | Watch Out For |
| :--- | :--- | :--- | :--- |
| **Query Rewriting** | Clean up messy Slack/chat English (*"it broke after cert thing"*) into crisp search words | Chatty, vague customer tickets | Adds 1 fast LLM call (~200ms) |
| **HyDE (Hypothetical Doc)** | Ask LLM to *guess* what an ideal KB paragraph would look like, then vector-search using that guess | Bridging casual user words to technical jargon | **Never use on exact error codes!** The LLM might guess the wrong error number. |
| **Query Decomposition** | Split 1 complex multi-symptom question into 2–4 mini-searches in parallel | Tickets mentioning version + region + symptom | Runs 2–4 searches (fast if run in parallel!) |
| **IRCoT (Iterative Retrieve-Read)** | Think 1 step $\rightarrow$ search $\rightarrow$ read Clue 1 (notice `mTLS-Terminator-v2`!) $\rightarrow$ search again for `mTLS-Terminator-v2` | Deep open-ended Tier-3 hunts when no graph exists | Slow (2–4 sequential LLM rounds!) |

---

## 2. What Is a Knowledge Graph & GraphRAG? (Explained From Zero)

A **Knowledge Graph (KG)** is literally a digital version of that detective corkboard made of two simple things:
- **Nodes (Pins on the board):** Things — both **Entities** (`PulseSDK`, `v4.4`, `eu-west`, `mTLS-Terminator-v2`, `ERR_AUTH_4012`) AND **Documents** (`REL-4.4`, `ARCH-EDGE-01`, `INC-2026-019`).
- **Edges (Red yarn between pins):** Connections showing *which entity appears in which document* and *which entities appear together*.

### How Personalized PageRank (HippoRAG) Walks the Board — Tiny Worked Example!
How does Google Search originally rank webpages? **PageRank!** Imagine dropping a tiny robot walker onto the graph and letting it take random steps along the yarn.

**Personalized PageRank (PPR)** — used in the breakthrough **HippoRAG (2024–2025)** architecture — adds one clever twist:
- Instead of teleporting anywhere randomly, every few steps (probability $\alpha = 0.25$) the walker **teleports back to the entities mentioned in the customer's ticket** (the **Seed Entities**, e.g., `PulseSDK`, `v4.4`, `eu-west`)!
- Watch what happens in 3 hops:
  - **Hop 0 (Seeds):** Walker starts at `v4.4` and `eu-west`.
  - **Hop 1:** From `v4.4` it walks into `REL-4.4` (and picks up `http2_keepalive_sec`). From `eu-west` it walks into `ARCH-EDGE-01` (and picks up `mTLS-Terminator-v2`).
  - **Hop 2:** **BOTH** `http2_keepalive_sec` AND `mTLS-Terminator-v2` have yarn pointing straight to **`INC-2026-019`**!
  - Traffic piles up heavily on **`INC-2026-019`**, **`ARCH-EDGE-01`**, and **`REL-4.4`** — all surfaced together in **<5 milliseconds with ZERO extra LLM calls!**

$$\mathbf{p}^{(t+1)} = \alpha \mathbf{s} + (1 - \alpha) \mathbf{M}^\top \mathbf{p}^{(t)}$$
*(In plain English: New visit score = 25% teleport back to query seeds $\mathbf{s}$ + 75% flow arriving from connected neighbors $\mathbf{M}^\top \mathbf{p}^{(t)}$.)*

---

## 3. Intermediate SOTA: Comparing the 3 Famous GraphRAG Flavors

When engineers say "GraphRAG," they usually mean one of three very different architectures. Knowing the difference saves months of wasted work:

| Architecture | How It Works (Plain English) | Where It Shines | Pragmatic Catch |
| :--- | :--- | :--- | :--- |
| **Microsoft GraphRAG** | Extracts all entities/relations, groups them into clusters (**Leiden communities**), and asks an LLM to pre-write a summary of every cluster | **"Big Picture" Global Questions:** *"What are the top 5 reliability themes across all 2026 outages?"* | Expensive LLM indexing bill; painful to update when 1 doc changes daily |
| **HippoRAG / HippoRAG 2** *(Built in our lab!)* | Builds a lightweight Entity $\leftrightarrow$ Doc graph and runs fast **Personalized PageRank (PPR)** from query seed entities | **Fast Multi-Hop Support Lookups:** Connects `v4.4` $\rightarrow$ `eu-west` $\rightarrow$ `INC-2026-019` in ~5ms! | Needs clean entity names (entity resolution!) |
| **LightRAG** | Stores both fine entity-pairs AND high-level topic keywords in vector + graph indexes with easy incremental inserts | Fast-changing KBs needing both local & thematic answers at lower cost | Newer ecosystem; still benefits from hybrid BM25 fusion |

---

## 4. The #1 Beginner Bug in GraphRAG: Entity Fragmentation!

Look what happens if three people write the same service name slightly differently:
- Doc 1 writes `"EdgeProxy"`
- Doc 2 writes `"edge-proxy"`
- Customer writes `"edge proxy"`

Without **Entity Resolution (Canonicalization)**, your graph creates **3 completely separate pins with ZERO yarn between them** — breaking the multihop chain completely!

**The Simple Fix:** Maintain a clean alias/canonicalizer map (`"edge proxy"`, `"edge-proxy"`, `"EdgeProxy v4"` $\rightarrow$ `"EdgeProxy"`) AND **always fuse Graph PPR with Hybrid BM25+Vector via RRF** so you never lose linear exact-match accuracy!

---

## Check Your Understanding (Quick Self-Quiz)

1. **Why did Week 2's Hybrid Search miss `ARCH-EDGE-01` or `INC-2026-019` on `Q-T4-01`?**
   <details><summary>Show Answer</summary>Because the bridge entity (`mTLS-Terminator-v2`) never appears in the customer's ticket! Single-hop search only matches text directly overlapping the ticket, whereas multihop/graph search walks 2–3 hops through shared entities (`eu-west`, `v4.4`, `http2_keepalive_sec`).</details>

2. **When would you pick HippoRAG (PPR) over Microsoft GraphRAG (Community Summaries)?**
   <details><summary>Show Answer</summary>Pick HippoRAG for fast, real-time single-ticket multi-hop retrieval (5ms, cheap incremental updates). Pick Microsoft GraphRAG for offline corpus-wide sensemaking ("Summarize our top systemic risks across 5,000 tickets this quarter").</details>

3. **Should GraphRAG *replace* Hybrid BM25+Vector Search?**
   <details><summary>Show Answer</summary>Almost never! Pure GraphRAG is weaker on simple linear lookups or documents with few extracted entities. In Week 4's lab you'll measure this directly: fusing Hybrid + Graph (or using Graph as a tool in Week 5) beats Graph-only.</details>

---

## Week 4 Lab, Readings & Debug Challenge

- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Watch single-hop Hybrid fail on `Q-T4-01` vs. Graph PPR surfacing the missing bridge docs.
  2. Run a **4-Way Ablation** across all 12 Tier 4 Multihop tickets (Hybrid Only vs. Graph Only vs. Query Decomposition vs. Fused Hybrid+Decomp+Graph) measuring Recall@5, MRR, and milliseconds!
  3. Prove live how turning **Entity Resolution** off breaks `eu west` / `edge proxy` / `http/2` retrieval — and turning it on recovers all 4 ground-truth docs!
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Fix entity fragmentation severing an `eu-west` outage graph.
- **Research Digest:** [readings.md](readings.md) — HippoRAG / HippoRAG 2, Microsoft GraphRAG, LightRAG, IRCoT, and HyDE.
