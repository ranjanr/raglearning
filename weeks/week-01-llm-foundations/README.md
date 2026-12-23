# Week 1: Foundations of LLMs for Retrieval-Aware Systems

> **New to AI or LLMs?** Read the 15-minute [Week 0: Plain-English Primer](../week-00-prerequisites-primer/README.md) first — zero prerequisites assumed!
>
> **Core Thesis:** Before building a single vector database, you need to understand *how an LLM actually reads, pays for, and gets confused by* the text you paste into it — and know **when you don't even need RAG**.

---

## Before You Start (3 Terms in Plain English)

1. **Prompt:** Everything you send to the LLM in one request (instructions + pasted documents + customer question).
2. **Token:** A small chunk of text (~3/4 of an English word) that LLMs process and bill you for.
3. **Context Window:** The LLM's "working desk" — the total tokens it can see at once (like 128,000 or 1,000,000 tokens).

---

## 1. Two Places an LLM Keeps Knowledge (Closed-Book vs. Open-Book)

Imagine hiring a brilliant support engineer. Where does their knowledge come from?
1. **What they memorized in school** $\rightarrow$ **Parametric Memory** (baked into the AI's model weights during training or fine-tuning).
2. **The company wiki & release notes open on their screen** $\rightarrow$ **Non-Parametric Memory** (external documents we retrieve and paste into the prompt).

### Concrete Example: Why Memorization (Fine-Tuning) Fails for Support
Suppose PulseStack ships hotfix `v4.4.2` at 2:00 PM today, fixing a billing bug (`INC-2026-014`).
- If you rely on **Fine-Tuning (Parametric Memory)**: you have to prepare training data, rent GPUs, retrain the model, re-test it, and deploy — taking days. Worse, you can **never** put Customer Acme's private tickets into shared model weights, or Customer Globex could accidentally extract them!
- If you rely on **RAG (Non-Parametric Memory)**: you simply add the new `v4.4.2` release note to your search index in **2 seconds**. The very next customer query reads it immediately — with an exact link `[REL-4.4]`!

| Dimension | Fine-Tuning (Memorized Weights) | RAG (Retrieved Context) |
| :--- | :--- | :--- |
| **Speed to update a fact** | Hours to weeks | **Seconds** (edit or delete one doc) |
| **Private per-customer data (ACLs)** | Unsafe (shared across all users) | **Exact** (only fetch authorized docs) |
| **Clickable citations** | Unreliable | **Exact** (`[KB-AUTH-01]`) |
| **Best used for** | Teaching *tone, formatting, JSON style* | Teaching *live facts, docs, release notes, tickets* |

> **Golden Rule:** Fine-tune to change **how the model talks**. Use retrieval (RAG) to change **what the model knows**.

---

## 2. How Tokenization Surprises Software Engineers (Worked Example)

Beginners often assume *"1 word = 1 token"*. That works fine for a novel, **not** for software support logs!

LLMs break text into subword pieces using **BPE (Byte-Pair Encoding)** — a dictionary of common letter patterns learned mostly from normal prose. Rare symbols, underscores, UUIDs, and numbers get chopped into tiny fragments.

### Worked Example: Counting Tokens Across 4 Support Snippets
Look at two strings of the **exact same length (~95 characters)**:

1. **Normal English sentence (96 chars):**
   > `"Users experience login failures when their identity provider clock drifts beyond thirty seconds."`
   - Splits into roughly **16 tokens** (~6 characters per token).
2. **JSON Error Log (94 chars):**
   > `'{"error":"ERR_AUTH_4012","trace_id":"9f8a7b6c-5d4e-3f2a-1b0c-9d8e7f6a5b4c","region":"eu-west"}'`
   - Every `{`, `"`, `:`, `_`, `-`, and random hex pair splits separately: `ERR` | `_` | `AUTH` | `_` | `40` | `12` | `9` | `f8` | `a7` ...
   - Splits into roughly **60–78 tokens** (~1.2–1.5 characters per token)!

**Why this matters in practice:**
- Pasting raw JSON logs or stack traces burns **4x–5x more tokens (and dollars)** per character than English prose.
- Because `ERR_AUTH_4012` and `ERR_AUTH_4013` only differ by the very last digit token (`12` vs `13`), vector search models frequently confuse them (we will see this live in Week 2!).

---

## 3. "Why Not Just Paste Our Entire Knowledge Base Into a 1M-Token LLM?"

This is the #1 question learners and managers ask today. Modern LLMs advertise huge context windows (200K–2M tokens). So why bother building RAG at all?

### Analogy: The Messy Desk Problem
Suppose I hand you a **300-page binder** containing:
- Page 4: An **old 2024 guide** saying *"Read webhook retries from `X-Pulse-Retry-Count`."*
- Pages 5–140: Unrelated billing, firewall, and Lambda docs.
- Page 141: A **2-line 2025 release note** saying *"`X-Pulse-Retry-Count` is deprecated; use `Pulse-Delivery-Attempt`."*
- Pages 142–300: More unrelated tickets.

Even if you *can* physically hold all 300 pages, you are much slower and much more likely to miss Page 141 than if someone handed you **just Page 141**!

LLMs suffer from **three measurable problems** when you dump too much into context:

1. **Lost in the Middle & Context Rot:**
   - Researchers (Liu et al., plus 2025–2026 Context Rot benchmarks) proved LLMs pay strongest attention to the **very beginning** and **very end** of a prompt, and drop accuracy on facts buried in the **middle** — especially when older, similar-looking distractors (like our `v3.9` KB) sit nearby!
   - **Takeaway:** Retrieval isn't just about fitting inside a token limit — **retrieval acts as a noise filter** so the LLM focuses 100% of its attention on the 3 right pages.
2. **Speed (Time-To-First-Token) & Memory (KV-Cache):**
   - Before generating its first word, the LLM has to read and compute attention across *every single input token* (called **prefill**), storing intermediate calculations in GPU memory called the **KV-Cache** (Key-Value Cache). Reading 40,000 tokens every time makes responses noticeably slower than reading 2,500 tokens.
3. **Money (Real Penny-by-Penny Math!):**

### Worked Cost Example: 100,000 Support Tickets / Month
Let's compare 3 ways to answer 100,000 support tickets using realistic API rates (e.g., `gpt-4.1` at \$2.00 / 1M input tokens, \$0.50 / 1M cached tokens, \$8.00 / 1M output tokens; `gpt-4.1-mini` at \$0.40 / 1M input, \$0.10 / 1M cached, \$1.60 / 1M output):

| Approach | Tokens Sent per Ticket | Calculation per Ticket | Monthly Bill (100k tickets) |
| :--- | :--- | :--- | :---: |
| **1. Naive Stuffing** (paste whole 40K-token KB every time) | 40,000 in (uncached), 350 out | `0.04 × $2.00 + 0.00035 × $8.00 = $0.0828` | **\$8,280 / mo** |
| **2. CAG — Cache-Augmented Generation** (same 40K KB stays **90% Prompt-Cached**) | 4,000 uncached + 36,000 cached in, 350 out | `0.004 × $2 + 0.036 × $0.50 + 0.00035 × $8 = $0.0288` | **\$2,880 / mo** |
| **3. Targeted RAG + Fast Model** (retrieve only top 3 docs = 2.5K tokens!) | 1,500 uncached + 1,000 cached in, 350 out | `0.0015 × $0.40 + 0.001 × $0.10 + 0.00035 × $1.60 = $0.00126` | **\$126 / mo** |

> **Wait — what is Prompt Prefix Caching?**
> Cloud LLM providers save the GPU math (KV-Cache) for the **start (prefix)** of your prompt for ~5–60 minutes. If Request #2 starts with the **exact same bytes** as Request #1 (same system instructions + same static docs), the provider skips recomputing them and gives you a **75%–90% discount**!
> **Crucial catch:** The instant a single character changes (e.g., putting `Current Time: 10:02:01` or `User: Alice` at line 1!), the cache breaks for everything after it! **Always put static instructions FIRST and dynamic per-ticket text LAST.**

---

## 4. Simple Decision Matrix: When Should You Actually Build RAG?

```mermaid
flowchart TD
    Start[New AI Support Project] --> Q1{"Is your entire KB tiny (<50K tokens),<br/>public to everyone, and rarely edited?"}
    Q1 -->|YES| CAG["Use CAG (Prompt-Cached Full Context)<br/>Skip vector DBs — keep it simple!"]
    Q1 -->|NO| Q2{"Need live updates, private per-tenant<br/>tickets, citations, or >50K tokens?"}
    Q2 -->|YES| RAG["Build RAG (Retrieval-Augmented Generation)"]
    Q2 -->|Also need custom tone/format?| Both["RAG + Optional Light Fine-Tuning"]
```

| Strategy | Pick This When... | Skip This When... |
| :--- | :--- | :--- |
| **Long-Context Stuffing** | One-off analysis of a single customer's log file | Repeated high-volume support queries |
| **CAG (Prompt-Cached Corpus)** | Small static public handbook (<50K–100K tokens), no per-customer secrets | Multi-tenant private tickets (each tenant needs different docs, breaking the cache!) |
| **RAG** | Growing KB, daily hotfixes, multi-tenant privacy, strict citations, low cost | A 3-page FAQ that fits cleanly in one cached prompt |
| **Fine-Tuning** | Changing output style, tone, or custom tool-calling behavior | Trying to memorize ephemeral release notes or private customer tickets |

---

## 5. Structured Outputs: Turning Messy Tickets Into Clean JSON

Before searching *anything*, smart RAG pipelines ask a fast, cheap LLM to turn messy human frustration into **clean, typed JSON** (called **Structured Output**).

### Worked Example: Raw Customer Ticket → Typed Triage JSON

**Raw Ticket:**
> *"Urgent P1! After upgrading PulseSDK to v4.4 in eu-west with mTLS enabled, webhook deliveries are silently dropping and we also saw ERR_WH_5041 on one retry!"*

**Structured JSON Output (`json_mode=True`):**
```json
{
  "component": "WebhookDispatcher",
  "product_version": "v4.4",
  "region": "eu-west",
  "severity": "P1",
  "error_codes": ["ERR_WH_5041"],
  "requires_escalation": false
}
```

Why is this tiny step so powerful? Because downstream code can now reliably filter by `product_version == "v4.4"`, query the `eu-west` database table, and look up exact error code `ERR_WH_5041` — without brittle regex hacks!

---

## Check Your Understanding (Quick Self-Quiz)

1. **Why does putting `timestamp = datetime.now()` at the very top of your system prompt hurt your bill?**
   <details><summary>Show Answer</summary>Prompt Prefix Caching matches from byte 0 forward. A changing timestamp at the start breaks the KV-cache prefix for the entire prompt, dropping cache savings from 75–90% to 0%.</details>

2. **Your company has 400 enterprise customers, each with their own private support tickets. Should you use CAG (stuffing everyone's tickets into a cached prompt) or RAG?**
   <details><summary>Show Answer</summary>RAG! Stuffing everyone's tickets together leaks data across tenants, and making 400 separate per-tenant stuffed prompts fragments the prompt cache and explodes cost.</details>

3. **True or False: If an LLM has a 1,000,000-token context window, pasting 50 irrelevant docs alongside 1 relevant doc has zero impact on answer accuracy.**
   <details><summary>Show Answer</summary>False! Because of Lost in the Middle and Context Rot, semantic distractors (especially deprecated v3 docs contradicting v4 docs) measurably degrade accuracy even well below the max context limit.</details>

---

## Week 1 Lab, Readings & Debug Challenge

- **Hands-On Lab:** Open [lab.ipynb](lab.ipynb) (working reference in [solution.ipynb](solution.ipynb)) — runs in `$0.00` offline mode or with your own API key in `.env`:
  1. Measure real tokenization inflation across prose, JSON error logs, stack traces, and tables.
  2. Run a **Position & Conflict Haystack Experiment** placing `REL-4.2` at the start, middle, and end alongside conflicting `KB-LEGACY-V3-01`.
  3. Model monthly unit costs for 100,000 tickets across Stuffing vs. CAG vs. Targeted RAG.
  4. Build a JSON Structured Support Triage extractor.
- **Debug Challenge:** [debug_challenge.md](debug_challenge.md) — Fix a \$18,000/month broken context-stuffing prototype.
- **Research Digest:** [readings.md](readings.md) — Original papers behind Lost in the Middle, Context Rot, CAG, and Lewis et al. (2020).
