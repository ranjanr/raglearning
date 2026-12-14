# Week 5 Reading Digest: Adaptive, Corrective & Agentic RAG + MCP

---

### 1. Corrective Retrieval Augmented Generation (CRAG)
- **Authors:** Shi-Qi Yan et al. (USTC, 2024)
- **Core Finding:** Adding a lightweight retrieval evaluator that classifies fetched documents into *Correct / Ambiguous / Incorrect* — triggering query refinement or fallback sources only when needed — dramatically improves robustness against poor initial retrieval.
- **Production Takeaway:** A fast CRAG confidence gate is also your cleanest lever for **calibrated abstention/escalation** on Tier 5 unanswerable tickets.

### 2. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection
- **Authors:** Akari Asai et al. (University of Washington / AI2, ICLR 2024)
- **Core Finding:** Trains LLMs to emit special reflection tokens (`Retrieve`, `IsRel`, `IsSup`, `IsUse`) so generation dynamically decides when to retrieve and critiques whether every claim is grounded.
- **Production Takeaway:** Even with off-the-shelf frontier APIs, implementing Self-RAG's `IsRel` (relevance) and `IsSup` (groundedness) checks as lightweight structured checks catches silent hallucinations before reaching customers.

### 3. Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity
- **Authors:** Soyeong Jeong et al. (KAIST, NAACL 2024)
- **Core Finding:** Routing queries by predicted complexity (no retrieval → single-step retrieval → multi-step iterative retrieval) matches multi-step accuracy while slashing median latency and compute cost.
- **Production Takeaway:** Never pay multihop agent latency on linear Tier 1–2 support queries.

### 4. ReAct: Synergizing Reasoning and Acting in Language Models
- **Authors:** Shunyu Yao et al. (Princeton / Google, ICLR 2023)
- **Core Finding:** Interleaving explicit reasoning traces (*Thought*) with external tool calls (*Action* → *Observation*) reduces hallucination and allows dynamic recovery when an initial search comes up empty.
- **Production Takeaway:** Always bound ReAct with `max_steps`, cycle detection, and structured tool schemas so agents fail gracefully into escalation packets.

### 5. Building Effective Agents & Model Context Protocol (MCP)
- **Source:** Anthropic Engineering (2024–2025) & MCP Open Specification
- **Core Finding:** Composable workflows (routing, evaluator-optimizer loops) outperform unconstrained autonomous loops in predictability and cost; MCP standardizes how any LLM client discovers and invokes enterprise search/database tools safely.
- **Production Takeaway:** Build your retrieval engine once as a clean ACL-enforcing MCP server, then connect chat UIs, Slack bots, and CLI triage tools without duplicating RAG logic.
