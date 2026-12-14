# System Architecture Evolution Map (Week 1 → Week 8)

This map tracks how **PulseStack Support Intelligence** evolves across the 8-week course. Every added layer must earn its place on the [SCOREBOARD](SCOREBOARD.md).

```mermaid
flowchart TB
    subgraph W1["Week 1: v0 Naive Baseline"]
        Q0[Support Ticket] --> Stuff[Stuff Raw KB into Long Context] --> LLM0[Frontier LLM]
    end

    subgraph W2W3["Weeks 2–3: v1 Measured Hybrid + Rerank"]
        Q1[Support Ticket] --> BM25[BM25 Lexical]
        Q1 --> Dense[Dense Embeddings + Context Prefix]
        BM25 --> RRF[Reciprocal Rank Fusion]
        Dense --> RRF
        RRF --> Rerank[Cross-Encoder Reranker] --> LLM1[Grounded LLM]
        LLM1 -.-> Eval[Week 3 Stratified Eval Harness]
    end

    subgraph W4W5["Weeks 4–5: v2–v3 Non-Linear Graph + Adaptive Agentic"]
        Q2[Support Ticket] --> Router{Adaptive Triage Router}
        Router -->|Tier 1-2 Linear| FastPath[Fast Hybrid RAG + Fast Model]
        Router -->|Tier 3 Version| VerPath[Version-Filtered Hybrid + Conflict Prompt]
        Router -->|Tier 4 Non-Linear| Agent[Bounded ReAct / MCP Agent]
        Agent <--> Tool1[Hybrid KB Search]
        Agent <--> Tool2[Knowledge Graph / HippoRAG PPR]
        Agent <--> Tool3[SQL Compatibility DB]
        Agent --> CRAG{CRAG Relevance Grader}
        CRAG -->|Low Confidence| Abstain[Calibrated Escalation Packet]
    end

    subgraph W6W7["Weeks 6–7: v4 Hardened Production"]
        User[Caller + AccessContext] --> ACL[Strict ACL Pre-Filter & Tenant Cache Key]
        ACL --> Cache{Tenant-Scoped Semantic Cache}
        Cache -->|Hit| SafeOut[PII/Secret Scrubber + Citation Verifier]
        Cache -->|Miss| Core[Adaptive RAG / Agent Core]
        Core --> Sanitize[Indirect Prompt Injection Sanitizer]
        Sanitize --> SafeOut
        Core -.-> OTel[OpenTelemetry Tracing & Cost Ledger]
    end
```

## Key Architectural Lessons Embedded in This Progression

1. **Never add complexity before Week 3 evaluation exists.** Without stratified retrieval vs. generation metrics, teams routinely add GraphRAG or multi-agent loops that *hurt* latency and accuracy on 70% of traffic.
2. **Fast paths protect your latency & margin.** In real software support, ~65–75% of tickets are linear Tier 1–2 queries; routing them to a 1-hop Hybrid + Fast Model path keeps median cost and latency tiny while reserving multi-hop Graph + Frontier reasoning for non-linear Tier 4 incidents.
3. **Security is an architectural boundary, not a prompt.** Multi-tenant ACL enforcement MUST happen as a pre-filter in the retriever AND as part of every cache key—never as a system prompt instruction ("please don't show other tenants' data").
