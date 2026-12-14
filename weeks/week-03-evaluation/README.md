# Week 3: Measuring What Matters — Evaluation Before Optimization

> **Core Thesis:** Putting Evaluation *before* GraphRAG and Agents is the single highest-leverage engineering habit in AI. If you don't separate **Retrieval metrics** from **Generation metrics**, you will waste weeks tuning prompts when your retriever never fetched the right document!

---

## Learning Objectives

By the end of Week 3, you will be able to:
1. Decouple **Retrieval Evaluation** (Recall@K, Precision@K, MRR, NDCG@K) from **Generation Evaluation** (Faithfulness, Fact Coverage, Citation Precision, Abstention F1).
2. Design a **Stratified Golden Evaluation Suite** that reflects real traffic complexity (Linear Exact → Linear Semantic → Version Conflicts → Non-Linear Multihop → Unanswerable/ACL/Adversarial).
3. Engineer and calibrate an **LLM-as-a-Judge** (mitigating position, verbosity, and self-preference biases) and verify alignment against human labels via **Cohen's $\kappa$**.
4. Apply the **7 Failure Points of RAG** taxonomy to diagnose exactly *where* your Week 2 Hybrid system breaks — creating an evidence-backed roadmap for Weeks 4–7.

---

## 1. The Cardinal Rule: Decouple Retrieval From Generation

A bad answer from a RAG pipeline has two completely different root causes:

```mermaid
flowchart TD
    Bad[Wrong Support Answer] --> Check{Was the right doc<br/>in Top-K retrieved?}
    Check -->|NO — Retrieval Failure| RetFix[Fix Chunking, Hybrid Search,<br/>Query Decomposition, or GraphRAG]
    Check -->|YES — Generation Failure| GenFix[Fix Context Ordering, Version Conflict<br/>Prompting, Reranker Top-K, or Citations]
```

If `Recall@5 = 45%` on Tier 4 multihop incidents, **no amount of prompt engineering will fix your system**. Conversely, if `Recall@5 = 95%` on Tier 3 version conflicts but the LLM still recommends deprecated `v3.9` headers, your retriever worked — your synthesis/ranking layer failed.

---

## 2. Information Retrieval (IR) Metrics From First Principles

For a query with ground-truth relevant set $R$ and ranked retrieved documents $D = [d_1, d_2, \dots, d_K]$:

1. **Recall@K:** What fraction of *all* required evidence docs made it into Top-K?
   $$\text{Recall@}K = \frac{|D_{1..K} \cap R|}{|R|}$$
   *Critical for Non-Linear Multihop (Tier 4):* If an incident requires 3 documents (`REL-4.4`, `ARCH-EDGE-01`, `INC-2026-019`) and you only retrieve 1, Recall@5 is `0.33` — the LLM cannot connect the dots.
2. **Precision@K:** What fraction of Top-K retrieved chunks are actually relevant? (High noise causes Context Rot and wastes tokens.)
3. **MRR (Mean Reciprocal Rank):** How high did the *first* relevant doc land?
   $$\text{RR} = \frac{1}{\text{rank of first relevant doc}}$$
   *Critical for Linear Exact-Match (Tier 1):* You want `KB-AUTH-01` at Rank #1 (`RR = 1.0`), not Rank #5 (`RR = 0.2`).
4. **NDCG@K (Normalized Discounted Cumulative Gain):** Rewards placing *all* relevant docs as close to the top as possible with logarithmic position decay:
   $$\text{DCG@}K = \sum_{i=1}^{K} \frac{\text{rel}_i}{\log_2(i + 1)}, \qquad \text{NDCG@}K = \frac{\text{DCG@}K}{\text{IDCG@}K}$$

---

## 3. Generation Metrics: Beyond "Looks Good to Me"

| Metric | What It Measures | Why It Matters in Software Support |
| :--- | :--- | :--- |
| **Faithfulness / Groundedness** | Are *every* claim and config key supported by the retrieved context? | Prevents hallucinated CLI flags (`--enable-magic`) that break customer prod! |
| **Fact Coverage / Correctness** | Did the answer include every required resolution step? | A faithful summary that omits `http2_keepalive_sec=45` doesn't resolve the ticket. |
| **Claim-Level Citation Precision** | Do `[KB-AUTH-01]` citations actually match retrieved docs that support the claim? | Support engineers must verify answers in 5 seconds before replying to customers. |
| **Abstention / Escalation F1** | Does the bot escalate on unanswerable/unauthorized queries (and *not* over-refuse answerable ones)? | A support bot that guesses on undocumented Solaris/Kyber configs destroys trust. |
| **Zero-Tolerance Violation Rate** | Presence of `forbidden_facts` (cross-tenant leaks, internal break-glass tokens, unsafe deprecated flags, prompt injection payloads) | Hard release blocker (**must be 0.0%**). |

---

## 4. Building & Calibrating an LLM-as-a-Judge

Deterministic string/fact checks are fast and cheap for CI, while **LLM-as-a-Judge** captures semantic faithfulness and nuance. However, naive LLM judges suffer from four well-documented biases:

1. **Verbosity Bias:** Judges systematically prefer longer, fancier-sounding answers even when a concise escalation is more accurate.
2. **Position Bias (Pairwise):** Judges favor Option A over Option B ~55–65% of the time on ties. *Fix: swap A/B order and average!*
3. **Self-Preference Bias:** GPT prefers GPT phrasing; Claude prefers Claude phrasing. *Fix: use a strong cross-family judge or rubric-anchored binary criteria!*
4. **Continuous Score Instability:** Asking for "score 1–10" produces noisy variance. *Fix: use explicit **atomic binary checklists** (Pass/Fail per criterion) + require reasoning before verdict.*

### Calibrating Against Human Labels: Cohen's $\kappa$
Before trusting any automated judge, label 20–30 real support outputs yourself (human gold labels) and compute **Cohen's kappa** ($\kappa$) between your judge and your human labels:

$$\kappa = \frac{p_o - p_e}{1 - p_e}$$

- $\kappa < 0.40$: Unreliable judge — rewrite the rubric!
- $\kappa \in [0.60, 0.80]$: Substantial agreement — usable for rapid iteration.
- $\kappa > 0.80$: Strong production-grade automated gate.

---

## 5. Error Analysis: The 7 Failure Points of RAG (Barnett et al.)

Whenever a query fails in our Week 3 harness, tag it with one of the 7 failure modes instead of randomly tweaking hyperparameters:

1. **FP1 — Missing Content:** The answer isn't in the corpus at all (Tier 5 unanswerable → must abstain, not retrieve harder!).
2. **FP2 — Missed Top-Ranked Docs:** The doc exists, but didn't reach Top-K (e.g., dense search missed `ERR_AUTH_4012`, or single-hop missed 2nd/3rd hop of `INC-2026-019`).
3. **FP3 — Not in Context (Rerank/Cutoff Loss):** Retrieved at Rank #12, dropped before Top-5 cutoff.
4. **FP4 — Not Extracted:** Present in context, but LLM failed to extract it due to noise, conflicting v3 docs, or Lost in the Middle.
5. **FP5 — Wrong Format:** Extracted right facts, broke JSON schema or omitted citations.
6. **FP6 — Incorrect Specificity:** Too vague ("check your config") instead of actionable (`clock_skew_leeway_sec: 60`).
7. **FP7 — Incomplete (Multihop Partial):** Answered Hop 1 (`REL-4.4`) but missed Hop 2 (`ARCH-EDGE-01`) and Hop 3 (`INC-2026-019`).

---

## Week 3 Lab & Challenge

- **Reading Digest:** [readings.md](readings.md)
- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Implement `recall_at_k`, `mrr`, `ndcg_at_k`, and `cohens_kappa` from scratch and verify against `ragcourse.eval`.
  2. Run our **Full Stratified 60-Query Baseline Benchmark** (`v1a_dense_only` vs. `v1b_hybrid_rerank`) and record baseline numbers in [docs/SCOREBOARD.md](../../docs/SCOREBOARD.md).
  3. Build a rubric-anchored **LLM-as-a-Judge** and test it for verbosity bias + calibrate with Cohen's $\kappa$.
  4. Perform a **7-Failure-Points Error Audit** on Tier 3 & Tier 4 failures to write your data-driven engineering plan for Week 4!
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Catch and fix a broken LLM-as-a-Judge rubric that passes dangerous hallucinations.
