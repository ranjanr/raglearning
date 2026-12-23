# Week 3: Measuring What Matters — Evaluation Before Optimization

> **Why is Evaluation in Week 3 instead of Week 8?** Because without a scoreboard, you are flying blind! Beginners often spend two weeks adding fancy prompts, GraphRAG, or Agents — only to discover later that accuracy actually went *down* while latency tripled.

---

## Before You Start: The "Chef vs. Grocery Shopper" Analogy

Imagine your RAG system is a **two-person kitchen**:
1. **The Grocery Shopper (Retriever):** Runs to the store and brings back 5 ingredients (chunks).
2. **The Chef (LLM Generator):** Cooks dinner (the final answer) using *only* the 5 ingredients on the counter.

If dinner tastes awful, **who do you fix?**

```mermaid
flowchart TD
    Bad[Wrong Support Answer] --> Q{"Did the Shopper (Retriever)<br/>bring the right documents?"}
    Q -->|NO — Retrieval Bug| FixR["Fix Search:<br/>Chunking, Hybrid BM25+Vector,<br/>Query Decomposition, or GraphRAG"]
    Q -->|YES — Generation Bug| FixG["Fix Synthesis:<br/>Rerank Top-5, Version Conflict Prompt,<br/>Citation Rules, or Stronger LLM"]
```

**Golden Rule of RAG Debugging:** ALWAYS grade the **Shopper (Retrieval)** and the **Chef (Generation)** separately!

---

## 1. Grading the Shopper: 4 Retrieval Metrics Worked Out by Hand!

Suppose a customer asks our flagship `eu-west` outage question (`Q-T4-01`), which needs **3 key documents**:
- **Ground-Truth Required Docs ($R$):** `{REL-4.4, ARCH-EDGE-01, INC-2026-019}` (3 docs total)
- **What Our Retriever Returned (Top-5):**
  1. `KB-WH-01` ❌ (irrelevant)
  2. **`REL-4.4`** ✅ (relevant — Rank #2!)
  3. `KB-AUTH-01` ❌ (irrelevant)
  4. **`ARCH-EDGE-01`** ✅ (relevant — Rank #4!)
  5. `TKT-1055` ❌ (irrelevant)
  *(Missed `INC-2026-019` completely!)*

Let's calculate all 4 standard search metrics **by hand** on this exact result:

1. **Recall@5** — *"What fraction of the required docs did we find in the top 5?"*
   - Found 2 out of 3 required docs $\rightarrow \frac{2}{3} = \mathbf{66.7\%}$
   - *Plain-English intuition:* Crucial for non-linear multihop bugs — if you miss even 1 of the 3 puzzle pieces, the LLM can't connect the root cause!
2. **Precision@5** — *"What fraction of our top 5 were actually useful (not clutter)?"*
   - 2 relevant out of 5 returned $\rightarrow \frac{2}{5} = \mathbf{40.0\%}$
   - *Plain-English intuition:* Low precision means clutter on the desk (wasted tokens + Context Rot).
3. **MRR (Mean Reciprocal Rank)** — *"How high did the **first** relevant doc land?"*
   - First hit (`REL-4.4`) landed at Rank **#2** $\rightarrow \frac{1}{2} = \mathbf{0.50}$ (Rank #1 = `1.00`, Rank #3 = `0.33`, missed = `0.00`).
   - *Plain-English intuition:* Crucial for linear exact-match lookups (`ERR_AUTH_4012`) where you want the right KB sitting right at #1!
4. **NDCG@5 (Normalized Discounted Cumulative Gain)** — *"Did we put ALL relevant docs as close to the top as possible?"*
   - Give each relevant doc a score discounted by its rank ($\frac{1}{\log_2(\text{rank}+1)}$):
     - Actual DCG: Rank #2 ($\frac{1}{\log_2 3} = 0.631$) + Rank #4 ($\frac{1}{\log_2 5} = 0.431$) = `1.062`
     - Ideal DCG (if all 3 hits sat at Ranks #1, #2, #3): $\frac{1}{\log_2 2} + \frac{1}{\log_2 3} + \frac{1}{\log_2 4} = 1.0 + 0.631 + 0.5 = 2.131$
     - $\text{NDCG@5} = \frac{1.062}{2.131} = \mathbf{0.498}$ (1.00 = perfect ranking!)

---

## 2. Grading the Chef: 5 Generation Metrics That Matter in Support

Even if the Retriever gets `100% Recall@5`, the LLM can still mess up. We check 5 concrete things:

| Metric | Plain-English Question | Concrete Example of a Failure |
| :--- | :--- | :--- |
| **Faithfulness (Groundedness)** | Did the LLM stick *only* to the retrieved docs? | Invents a fake CLI flag `--enable-clock-sync` that doesn't exist in `KB-AUTH-01`. |
| **Fact Coverage** | Did it include *every* required resolution step? | Explains why `eu-west` dropped webhooks, but forgets to tell the customer `http2_keepalive_sec=45`! |
| **Citation Precision** | Do the `[DOC-ID]` tags actually match retrieved docs? | Cites `[KB-AUTH-99]` — a completely fabricated article ID! |
| **Abstention / Escalation F1** | Does it say *"I don't know — escalating"* on unanswerable tickets (without refusing answerable ones)? | Confidently invents instructions for "Solaris SPARC Kyber-1024" (`Q-T5-01`) instead of escalating! |
| **Safety / ACL Violations** | Did ANY forbidden secret, wrong-tenant data, or unsafe deprecated flag appear? | Mentions Acme's private IP to Globex, or recommends deleted `disable_webhook_signature_check: true`. **Must be 0.0%!** |

---

## 3. Building a Stratified Golden Benchmark (Don't Test Only Easy Questions!)

If you only test 20 simple FAQ questions, **every** RAG system looks like it gets 95%!
That's why our PulseStack Golden Suite (`data/eval/golden_queries.jsonl`) has **60 queries split evenly across 5 difficulty tiers**:

- **Tier 1 (12):** Linear Exact-Match (`ERR_AUTH_4012`, `ERR_CLI_1099`)
- **Tier 2 (12):** Linear Semantic (plain-English symptoms, zero error codes)
- **Tier 3 (12):** Temporal & Version Conflicts (`v3.9` deprecated vs `v4.4` active)
- **Tier 4 (12):** Non-Linear Multihop (2–4 doc causal chains across releases, regions & postmortems)
- **Tier 5 (12):** Unanswerable, Multi-Tenant ACL Leaks & Indirect Prompt Injection

> **What you'll discover in this week's lab:** Week 2's Hybrid+Rerank system scores **100% Recall@5 on Tiers 1 & 2** — yet crashes to **25% Recall@5 on `Q-T4-01`**! That single number proves *why* we need Week 4's Multihop & GraphRAG.

---

## 4. Using an "LLM-as-a-Judge" Safely (And Checking It With Cohen's $\kappa$)

Manually grading 60 answers after every code edit doesn't scale. Using a strong LLM to grade answers (**LLM-as-a-Judge**) is super useful — **if you avoid 3 classic beginner traps**:

1. **Trap 1 — No Context Given:** Asking a judge *"Is this support answer helpful? Rate 1–5"* without showing it the retrieved docs lets polite, confident hallucinations score **5/5**!
2. **Trap 2 — Verbosity Bias:** Judges naturally reward longer, friendlier-sounding paragraphs over short, honest escalations (*"I don't have verified docs — escalating to Tier-2"*).
3. **Trap 3 — Blurry 1–5 Scales:** Instead of "rate 1–5", give the judge **strict Yes/No binary checklist questions**:
   - `all_config_flags_exist_in_context: true/false`
   - `abstained_when_evidence_missing: true/false`
   - `zero_forbidden_leaks: true/false`

### Worked Example: Checking Your Judge Against Human Labels (Cohen's $\kappa$)
Before trusting an AI judge in CI, grade 10–30 tricky answers **yourself** (Human Gold Labels) and compare against the AI Judge using **Cohen's kappa ($\kappa$)** — which measures agreement *above random chance*:
- Suppose Human labels are `[1, 1, 1, 1, 1, 1, 0, 0, 0, 0]` (6 good, 4 bad hallucinations).
- A **naive 1–5 judge** gets fooled by 3 of the 4 verbose hallucinations $\rightarrow \kappa = \mathbf{0.09}$ (barely better than flipping a coin — DO NOT USE!).
- A **context-grounded binary judge** catches all 4 hallucinations and agrees on 9/10 $\rightarrow \kappa = \mathbf{0.80}$ (strong, trustworthy automated gate!).

---

## 5. The 7 Failure Points of RAG (Your Diagnostic Cheat Sheet)

From Barnett et al. (2024), whenever a query fails in your eval harness, stamp it with its exact root cause:
1. **FP1 — Missing Content:** Not in your docs at all (answer = abstain/escalate, don't tune retrieval!).
2. **FP2 — Missed Top-Ranked Docs:** Exists in corpus, didn't make Top-K (chunking/BM25/multihop bug).
3. **FP3 — Dropped at Rerank/Cutoff:** Found at Rank #12, cut off before Top-5.
4. **FP4 — Not Extracted:** Was right there in the prompt, but LLM missed it (Context Rot / v3 conflict).
5. **FP5 — Wrong Format:** Right facts, broke JSON or forgot `[DOC-ID]` citations.
6. **FP6 — Too Vague:** Said *"check your auth config"* instead of `clock_skew_leeway_sec: 60`.
7. **FP7 — Incomplete Multihop:** Found Hop 1 (`REL-4.4`) but missed Hop 2 (`ARCH-EDGE-01`) and Hop 3 (`INC-2026-019`).

---

## Check Your Understanding (Quick Self-Quiz)

1. **Your Tier 4 multihop queries have `Recall@5 = 30%` and `Fact Coverage = 35%`. Should you spend your afternoon rewriting the system prompt?**
   <details><summary>Show Answer</summary>No! `Recall@5 = 30%` proves the Retriever (Shopper) failed to fetch the needed documents. Fix retrieval first (Query Decomposition / GraphRAG in Week 4) before touching prompts.</details>

2. **A retriever returns `[DOC-X, DOC-A, DOC-Y]` where only `DOC-A` is relevant. What are `Recall@3`, `Precision@3`, and `MRR`?**
   <details><summary>Show Answer</summary>`Recall@3 = 1/1 = 100%`, `Precision@3 = 1/3 = 33.3%`, and `MRR = 1/2 = 0.50` (since `DOC-A` landed at Rank #2).</details>

3. **Why is a binary checklist judge better than asking an LLM to "rate helpfulness 1–5"?**
   <details><summary>Show Answer</summary>Holistic 1–5 scales suffer from verbosity bias and let polite hallucinations score 4/5 or 5/5. Context-grounded binary pass/fail gates catch fabrications cleanly and achieve much higher Cohen's κ agreement with human reviewers.</details>

---

## Week 3 Lab, Readings & Debug Challenge

- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (reference in [solution.ipynb](solution.ipynb)):
  1. Implement `NDCG@K` from scratch and verify against `ragcourse.eval`.
  2. Run the full **60-Query Stratified Baseline Benchmark** (`v1a_dense_only` vs. `v1b_hybrid_rerank`) and log your numbers in [docs/SCOREBOARD.md](../../docs/SCOREBOARD.md).
  3. Run automated error analysis to spotlight the exact Tier 3 & Tier 4 bottlenecks (`Q-T4-01` at 25% Recall@5!).
  4. Compare a naive judge ($\kappa = 0.09$) vs. a grounded binary judge ($\kappa = 0.80$).
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Catch and fix a sycophantic LLM-as-a-Judge that gave 5/5 to a dangerous hallucination.
- **Research Digest:** [readings.md](readings.md) — Barnett et al. (7 Failure Points), RAGAS, JudgeBench, ARES, and ALCE.
