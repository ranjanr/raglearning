# Week 5 Debug Challenge: The Runaway Agentic Retry Loop

## Incident Briefing

After deploying a ReAct Agentic RAG loop to Tier-1 support, your on-call dashboard pages at 2 AM:
- A single customer asked `Q-T5-01`: *"Does PulseStack v4.5 support GraphQL subscriptions over gRPC-Web on Solaris SPARC?"*
- The agent burned **\$1.42 and 48 seconds** making **19 sequential LLM + retrieval calls** before hitting a gateway 504 timeout — and *still* returned nothing useful!

## Buggy Agent Loop

```python
def runaway_agent_loop(query: str, hybrid, llm):
    history = []
    # BUG 1: Unbounded `while True` loop with NO max_steps or token budget!
    while True:
        hits = hybrid.search(query, top_k=3)
        ok, conf = grade_retrieved_evidence(query, hits)
        if ok:
            return hits
        # BUG 2: Rewrites query slightly and retries forever — never detects repeated docs or abstains!
        query = query + " documentation details"
        history.append((query, [h.chunk.doc_id for h in hits]))
```

## Your Diagnostic Tasks

1. Identify the **three missing production guardrails** in `runaway_agent_loop`:
   - Step & latency/token budget (`max_steps`)
   - Cycle / diminishing-returns detection (stop early if two consecutive iterations return identical document sets!)
   - Graceful **CRAG Abstention / Tier-2 Escalation Packet** fallback when the budget expires with low confidence.
2. Refactor `runaway_agent_loop` into a safe bounded investigator that terminates in $\le 3$ steps on `Q-T5-01` and returns a structured Escalation Packet listing what was searched and why it escalated.

<details>
<summary>Click to reveal Reference Fix</summary>

```python
def safe_bounded_loop(query: str, hybrid, graph, access, max_steps: int = 3):
    seen_doc_sets: set[frozenset[str]] = set()
    collected = []
    for step in range(1, max_steps + 1):
        hits = hybrid.search(query, top_k=5, access=access) if step == 1 else graph.search(query, top_k=5, access=access)
        doc_sig = frozenset(h.chunk.doc_id for h in hits)
        collected.extend(hits)
        ok, conf = grade_retrieved_evidence(query, collected)
        if ok:
            return {"status": "resolved", "steps": step, "confidence": conf, "docs": sorted(doc_sig)}
        if doc_sig in seen_doc_sets or not hits:
            break  # Cycle or empty-result early exit!
        seen_doc_sets.add(doc_sig)

    return {
        "status": "escalate_tier2",
        "steps": step,
        "reason": "Insufficient verified evidence after bounded hybrid + graph investigation.",
        "searched_query": query,
    }
```

</details>
