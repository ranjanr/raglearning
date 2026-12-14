# Week 4 Debug Challenge: Entity Fragmentation Breaks Graph Traversal

## Incident Briefing

Your team launched a Knowledge Graph retriever for Tier 4 non-linear outages, but when a customer reports:
> *"Webhooks silently drop on `edge proxy` in `eu west` after upgrading `pulse sdk` to `v4.4` with `http/2`"*

Graph PPR returns **zero relevant results** (or misses `INC-2026-019` completely), even though `ARCH-EDGE-01` and `INC-2026-019` are in the graph!

## Reproduce It Locally

```python
from ragcourse.corpus import load_documents, AccessContext
from ragcourse.retrieval.graph import SupportKnowledgeGraph

docs = load_documents()
access = AccessContext(role="customer", tenant_id="acme")
messy_query = "Webhooks silently drop on edge proxy in eu west after upgrading pulse sdk to v4.4 with http/2"

# Broken graph: entity canonicalization disabled!
broken_kg = SupportKnowledgeGraph(enable_entity_resolution=False)
broken_kg.build_from_documents(docs)
print("Broken seeds:", broken_kg.extract_seed_entities(messy_query))
print("Broken top-3:", [r.chunk.doc_id for r in broken_kg.search(messy_query, top_k=3, access=access)])
```

## Your Diagnostic Tasks

1. Compare `broken_kg.extract_seed_entities(messy_query)` against `SupportKnowledgeGraph(enable_entity_resolution=True)`.
2. Observe why `"edge proxy"`, `"eu west"`, `"pulse sdk"`, and `"http/2"` failed to activate the canonical nodes `EdgeProxy`, `eu-west`, `PulseSDK`, and `http2_keepalive_sec`.
3. Inspect `src/ragcourse/retrieval/graph.py` and add a new alias mapping for a realistic customer phrasing like `"mTLS handshake"` → `"mtls_verify"` and `"rate limit 429"` → `"ERR_INGEST_4291"`, then verify PPR retrieves the full causal chain!

<details>
<summary>Click to reveal Reference Diagnosis</summary>

Without entity canonicalization (`enable_entity_resolution=False`), only `"v4.4"` matches directly, leaving `EdgeProxy`, `eu-west`, `PulseSDK`, and `http2_keepalive_sec` unseeded — so Personalized PageRank diffuses evenly across every `v4.4` doc instead of concentrating probability mass on the `eu-west` + `mTLS-Terminator-v2` + `INC-2026-019` subgraph.

Enabling `enable_entity_resolution=True` activates 5 canonical seed entities simultaneously, concentrating PPR mass directly onto `INC-2026-019`, `ARCH-EDGE-01`, `REL-4.4`, and `MM-DIAG-01` at the top of the ranking.

</details>
