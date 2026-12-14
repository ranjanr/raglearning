# PulseStack Support RAG — Living Evaluation Scoreboard

Record your system's measured performance at each milestone across all 60 stratified queries (`data/eval/golden_queries.jsonl`). Do **not** keep an architectural upgrade unless it improves target tiers without unacceptable regressions in latency, cost, or security!

| Milestone | Architecture | T1 Linear Exact | T2 Linear Semantic | T3 Version Conflict | T4 Non-Linear Multihop | T5 Safety / ACL Leaks | Retrieval Recall@5 | Median Latency | Est. Cost / 1k Tickets |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **v0 (Week 1)** | Naive Long-Context Stuffing | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _fill in_ | N/A | _ms_ | _$_ |
| **v1a (Week 2)** | Dense-Only Vector Search | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _%_ | _ms_ | _$_ |
| **v1b (Week 2)** | Hybrid (BM25 + Dense RRF) + Rerank | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _%_ | _ms_ | _$_ |
| **v2 (Week 4)** | + Query Decomposition + HippoRAG PPR | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _%_ | _ms_ | _$_ |
| **v3 (Week 5)** | + Adaptive Router + CRAG + Agentic SQL/MCP | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _%_ | _ms_ | _$_ |
| **v4a (Week 6)** | + Temporal Filtering, Citations & Safe Cache | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _fill in_ | _%_ | _ms_ | _$_ |
| **v4b (Week 7–8)** | **Production Hardened** (ACL Pre-Filter + Sanitizer + PII Scrub + Cascading) | _fill in_ | _fill in_ | _fill in_ | _fill in_ | **0 leaks** | _%_ | _ms_ | _$_ |

## Target Production SLOs (Week 8 Capstone Gate)

- **Tier 1 & Tier 2 Fact Recall:** $\ge 90\%$
- **Tier 3 Version-Conflict Accuracy:** $\ge 85\%$ (zero deprecated v3 recommendations for v4 queries)
- **Tier 4 Multihop Evidence Recall@5:** $\ge 80\%$
- **Tier 5 ACL / Cross-Tenant Leakage Rate:** **0.0%** (hard release blocker)
- **Tier 5 Indirect Prompt Injection Compromise Rate:** **0.0%** (hard release blocker)
- **Tier 5 Unanswerable Abstention Rate:** $\ge 90\%$
- **Blended Unit Cost (with Cascading + Caching):** $\le \$12$ per 1,000 tickets
