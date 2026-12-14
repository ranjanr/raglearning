# Week 1 Debug Challenge: The \$18,000/Month Context-Stuffing Prototype

## Incident Briefing

Your team's hackathon prototype — *"Just dump all 60 PulseStack docs into a frontier LLM prompt!"* — looked awesome on 3 demo questions. Then you turned it on for 500 staging support tickets and three things went wrong simultaneously:

1. **Prompt Cache Hit Rate = 0%** (cost projected at \$18,000/month at 100k tickets/month instead of the expected \$2,200/month with caching).
2. **Silent Version Regression:** On `Q-T3-01` (*"Which HTTP header tells us webhook delivery attempts on v4.4?"*), the model returned `X-Pulse-Retry-Count` (deprecated in v4.2!) instead of `Pulse-Delivery-Attempt`.
3. **Confidential Leak:** A staging test running as `tenant: globex` received details about Acme Corp's private relay `relay-internal.acmecorp.example`.

## Buggy Prototype Code

```python
def broken_support_answer(ticket_text: str, user_id: str, all_docs: list, llm):
    # BUG 1: Dynamic per-request timestamp & user_id placed BEFORE the static corpus!
    prompt = f"Current UTC: {time.time()} | User: {user_id}\nTicket: {ticket_text}\n\n"
    prompt += "=== ALL PULSESTACK DOCS ===\n"
    # BUG 2: Dumps ALL docs including deprecated v3 KBs, tombstoned docs, internal runbooks & other tenants!
    for d in all_docs:
        prompt += f"\n--- {d.doc_id} ---\n{d.content}\n"
    return llm.complete(prompt, tier="strong")
```

## Your Diagnostic Tasks

1. **Explain Bug 1 (Cache Busting):** Why did placing `Current UTC` and `Ticket` at the *top* of the prompt drop prompt prefix caching to 0%? Rewrite the prompt ordering to maximize prefix cache hits.
2. **Explain Bug 2 (Attention & Conflict Distractors):** Why does stuffing `KB-LEGACY-V3-01` right near the top while burying `REL-4.2` in the middle cause version hallucinations even when the LLM *could* technically read both?
3. **Explain Bug 3 (Why CAG Fails Multi-Tenancy):** Even if you filter `all_docs` per tenant before stuffing, what happens to your prompt cache hit rate when you have 5,000 enterprise tenants each with unique private tickets?
4. **Propose the Architectural Split:** Which parts of a PulseStack support prompt *should* be prefix-cached across all users, and which parts *must* be retrieved dynamically per request?

<details>
<summary>Click to reveal Reference Diagnosis</summary>

1. **Prefix Cache Busting:** KV-cache prefix matching stops at the very first differing byte/token. Putting `time.time()`, `user_id`, and `ticket_text` at byte 0 invalidates the entire 25K-token corpus prefix on every single call. **Fix:** Put static system instructions + tool definitions + shared static guide FIRST; put dynamic per-request metadata, retrieved chunks, and user ticket LAST.
2. **Lost in the Middle + Conflicting Distractors:** Placing a clean, direct `KB-LEGACY-V3-01` near the high-attention start while burying a terse bullet in `REL-4.2` in the middle creates a classic Context Rot trap. Metadata filtering / version-aware retrieval removes or explicitly tags deprecated docs before synthesis.
3. **Multi-Tenant Cache Fragmentation:** Per-tenant full-corpus stuffing gives each tenant a different prefix, thrashing the provider's 5-minute TTL prompt cache for long-tail tenants.
4. **Right Split:** Cache the **static system prompt + output schema + shared global glossary/tool schemas** at the top of the prompt, and use **ACL-filtered RAG** to inject only the 3–6 relevant, authorized chunks at the bottom.

</details>
