# Week 0: Start Here — Plain-English Primer for Beginners

> **No AI or Search background? Start here!** In 15 minutes, this guide gives you every foundational mental model you need to follow Weeks 1 through 8 with confidence — using simple everyday analogies and tiny worked examples.

---

## 1. How Does an LLM Actually Work? (The "Closed-Book Exam" Analogy)

Think of a **Large Language Model (LLM)** — like ChatGPT, Claude, or Gemini — as a brilliant college graduate taking a **closed-book exam**:

- During **training**, it read trillions of words from the public internet, books, and code. Everything it remembered is baked into its internal numbers (called **weights** or **parametric memory**).
- When you send it a message (a **prompt**), it reads your text and predicts the most helpful next word (technically, **token**) one piece at a time.
- **The catch:** It has **never seen** your company's internal knowledge base, yesterday's software release notes, or Customer Acme's private support tickets. If you ask it about something it never saw during training, it may **hallucinate** — confidently inventing a plausible-sounding but completely fake answer!

### Key Terms You'll Hear Immediately
- **Prompt:** The text you send to the LLM. Usually split into:
  - **System prompt** (the "job description", e.g., *"You are a careful PulseStack support engineer. Only answer from the provided documents."*)
  - **User prompt** (the actual question + any pasted documents).
- **Token:** The small word-pieces an LLM reads and charges money for. Roughly 1 English word $\approx 1.3$ tokens (`"authentication"` might be 1–2 tokens, while `"ERR_AUTH_4012"` might split into 5 tokens!).
- **Context Window:** The LLM's "working desk" — the maximum number of tokens it can look at in a single request (your prompt + the documents you paste + its reply).
- **Temperature:** A creativity dial from `0.0` (focused, repeatable, deterministic — best for support & RAG!) to `1.0+` (creative brainstorming).

---

## 2. What Is RAG? (The "Open-Book Exam" Analogy)

**RAG** stands for **Retrieval-Augmented Generation**. That sounds fancy, but the idea is dead simple:

> **Turn a closed-book exam into an open-book exam!**

Imagine a sharp new support intern sitting next to a giant filing cabinet of company manuals, release notes, and past tickets:

```mermaid
flowchart LR
    Q["1. Customer asks:<br/>'Why did ERR_AUTH_4012 happen?'"] --> S["2. RETRIEVE<br/>Search the filing cabinet<br/>and pull the top 3 relevant pages"]
    S --> P["3. AUGMENT<br/>Hand the question + those 3 pages<br/>to the LLM"]
    P --> G["4. GENERATE<br/>LLM reads ONLY those pages<br/>and writes a cited answer"]
```

Notice the **two halves** of RAG:
1. **Retrieval (Finding the right pages):** Search engineering! If you hand the LLM the *wrong* pages from the filing cabinet, even the smartest model on earth will give the wrong answer.
2. **Generation (Reading & Answering):** Prompting & synthesis! Handing the LLM clean, trustworthy pages so it writes an accurate, cited reply — or says *"I don't see this in the docs; let's escalate."*

---

## 3. What Are Keywords, Embeddings & Vectors? (A 2D Map Analogy)

How do computers search a filing cabinet of 100,000 support docs? There are **two main ways**, and understanding both is half of modern RAG!

### Method A: Keyword Search (Exact Word Matching — like `Ctrl+F` on steroids)
Suppose a customer types:
> `"Getting ERR_AUTH_4012 on Okta login"`

Keyword search (the famous algorithm is called **BM25**, taught in Week 2) looks for documents containing those exact rare words (`ERR_AUTH_4012`, `Okta`).
- **Great at:** Exact error codes, config flags (`clock_skew_leeway_sec`), version numbers (`v4.4`).
- **Weak at:** Different wording! If the customer writes *"Users get kicked back to the sign-in screen"* while the doc says *"Authentication session rejected due to expired token"*, they share **zero words** — keyword search misses it!

### Method B: Vector / Semantic Search (Searching by *Meaning*)
An **Embedding Model** is a specialized neural network that reads any sentence and turns its *meaning* into a list of numbers — called a **vector** (think of GPS coordinates on a giant "Map of Meaning").

Let's see a tiny 2-number example (`[Auth/Login Score, Billing/Money Score]`):

| Text | Tiny 2D Vector `(Auth, Billing)` | Where it sits on the map |
| :--- | :---: | :--- |
| `"Users kicked back to sign-in screen"` | `(0.95, 0.05)` | Far right (Auth neighborhood!) |
| `"SSO authentication token rejected"` | `(0.92, 0.08)` | Right next to it! |
| `"Invoice double-charged my credit card"` | `(0.05, 0.96)` | Straight up (Billing neighborhood!) |

Even though `"Users kicked back to sign-in screen"` and `"SSO authentication token rejected"` share **zero exact words**, their vectors point in almost the **exact same direction**!

We measure how close two vectors point using **Cosine Similarity** (from `-1` opposite, `0` unrelated, to `1.0` identical meaning):
- `cosine("kicked back to sign-in", "SSO token rejected")` $\approx 0.999$ (huge match!)
- `cosine("kicked back to sign-in", "Invoice double-charged")` $\approx 0.10$ (unrelated!)

> **Real-world note:** Real embedding models use 256 to 3,072 numbers instead of 2, so they can represent hundreds of concepts at once (auth, webhooks, TLS, Python, memory leaks, timeouts, etc.) — but the math is the exact same direction-matching idea!

### The Punchline: **Hybrid Search**
Because Keyword Search nails exact codes (`ERR_AUTH_4012`) and Vector Search nails paraphrased meaning (`"kicked back to sign-in"`), production RAG systems **run BOTH and merge the results**!

---

## 4. What Is a "Linear" vs. "Non-Linear" Support Issue?

This entire course is anchored on realistic customer software support cases for a fictional developer platform called **PulseStack**. Understanding the jump from **linear** to **non-linear** issues explains why the course has 8 weeks!

### Linear Issue (Weeks 1–2): One Question → One Document
- **Customer Ticket:** *"Our Okta SSO login fails with `ERR_AUTH_4012`. How do we fix it?"*
- **Why it's linear:** Everything needed to solve it lives in **one single article** (`KB-AUTH-01`): cause = clock skew > 30s, fix = set `clock_skew_leeway_sec: 60`.
- **What solves it:** Good chunking + Hybrid Search + Reranking.

### Non-Linear Issue (Weeks 4–5): One Symptom → A Chain of 3–4 Hidden Clues
- **Customer Ticket:** *"After upgrading PulseSDK from v4.2 to v4.4 on `eu-west` with mTLS enabled, webhooks silently drop with zero error logs!"*
- **Why it's non-linear:** **No single document has the full answer!** You have to connect three clues across three different files:
  1. **Release Note (`REL-4.4`)** says: *PulseSDK v4.4 turned on HTTP/2 keepalive = 120 seconds by default.*
  2. **Architecture Spec (`ARCH-EDGE-01`)** says: *`eu-west` still runs legacy `mTLS-Terminator-v2` (unlike `us-east`).*
  3. **Incident Postmortem (`INC-2026-019`)** says: *`mTLS-Terminator-v2` silently kills idle HTTP/2 connections at 60 seconds without telling anyone — fix by setting `http2_keepalive_sec=45`!*
- Notice the missing bridge: the customer **never mentioned `mTLS-Terminator-v2`** because they don't know our internal server hardware! That's why we need **Knowledge Graphs** (Week 4) and **Agentic Multi-Step Tools** (Week 5).

---

## 5. How to Use This Course (Beginner & Intermediate Tracks)

You don't need to memorize every formula on Day 1. Follow this loop each week:
1. **Read the Week's `README.md`** — every week starts with plain-English intuition and tiny worked examples *before* introducing research and production patterns.
2. **Try the Quick Self-Quiz** at the bottom of the `README.md`.
3. **Run `lab.ipynb` in Jupyter** — start in free **`$0.00` offline mode** (no API key required!) to see the mechanics work immediately, then plug in an OpenAI, Anthropic, or Gemini key in `.env` whenever you're ready to see live frontier LLM responses.
4. **Attempt the `debug_challenge.md`** — fixing a broken system teaches you 3x faster than reading theory alone.
5. **Skim `readings.md`** whenever you want the original research papers behind each technique.

---

## 6. Plain-English Mini Glossary (Bookmark This!)

| Term | Plain-English Meaning | First Covered |
| :--- | :--- | :---: |
| **Chunking** | Slicing long documents into smaller searchable paragraphs before indexing. | Week 2 |
| **BM25** | Smart keyword search that rewards rare matching words and penalizes bloated docs. | Week 2 |
| **Embedding / Vector** | A list of numbers capturing the *meaning* of a piece of text. | Week 2 |
| **RRF (Reciprocal Rank Fusion)** | A simple formula to merge two ranked search lists (e.g., Keyword + Vector) fairly. | Week 2 |
| **Reranker (Cross-Encoder)** | A slower, smarter second-pass model that carefully re-reads the top 15 results to pick the best 5. | Week 2 |
| **Recall@K / MRR / NDCG** | Grades for your *search engine* (Did it find the right docs? Did it rank them #1?). | Week 3 |
| **Faithfulness / Groundedness** | Did the LLM stick strictly to the retrieved docs without making anything up? | Week 3 |
| **Abstention** | Saying *"I don't have verified docs for this—escalating"* instead of hallucinating. | Week 3 |
| **Multihop / GraphRAG** | Following links between people, services, versions, and incidents across multiple docs. | Week 4 |
| **Agentic RAG / ReAct** | Letting an LLM decide which search/database tool to call next in a bounded loop. | Week 5 |
| **MCP (Model Context Protocol)** | A standard USB-C-like plug for connecting AI apps to search & database tools. | Week 5 |
| **Tombstoning** | Permanently deleting/blocking a retired document across *every* index and cache. | Week 6 |
| **Semantic Cache** | Saving past answers so a near-identical question gets an instant `$0` reply. | Week 6 |
| **ACL (Access Control List)** | Permissions ensuring Customer A can never see Customer B's tickets or internal docs. | Week 7 |
| **Indirect Prompt Injection** | Sneaky instructions hidden inside a support ticket/log trying to hijack the AI. | Week 7 |

---

Ready? Jump straight into **[Week 1: Foundations of LLMs for Retrieval-Aware Systems](../week-01-llm-foundations/README.md)**!
