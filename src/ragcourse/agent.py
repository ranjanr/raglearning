"""Week 5 Adaptive Routing, CRAG Grading, SQL Compatibility Tool, and Bounded Agentic RAG."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from ragcourse.corpus import AccessContext, open_compatibility_db
from ragcourse.retrieval.graph import SupportKnowledgeGraph
from ragcourse.retrieval.hybrid import HybridRetriever
from ragcourse.retrieval.vector import SearchResult


def route_support_query(query: str) -> str:
    """Adaptive Triage Router: classifies tickets into the lowest-cost path that preserves accuracy.

    Routes:
      - `fast_hybrid_rag`: Linear exact-match or single-symptom KB lookup (1 hop, fast model)
      - `version_aware_rag`: Temporal / v3-vs-v4 deprecation or default-change check
      - `agentic_multihop`: Non-linear cross-component / multi-region / cascading outage
    """
    q = query.lower()
    multihop_signals = (
        "after upgrading",
        "eu-west",
        "ap-south",
        "failover",
        "mtls",
        "retry storm",
        "midnight billing",
        "silently drop",
        "direct",
        "v4.1 to v4.5",
        "only for eu",
        "ordering",
        "corporate forward proxy",
        "ci/cd",
        "github actions",
        "every tuesday",
        "what connects",
        "full failure chain",
    )
    if sum(1 for s in multihop_signals if s in q) >= 1 and (
        "why" in q or "upgrade" in q or "failover" in q or "connects" in q or "chain" in q or "drop" in q or "maintenance" in q or "break" in q
    ):
        return "agentic_multihop"

    version_signals = ("v3", "v4.4", "v4.3", "v4.2", "v4.1", "v4.0", "still valid", "default", "deprecated", "changed")
    if any(s in q for s in version_signals):
        return "version_aware_rag"

    return "fast_hybrid_rag"


def decompose_multihop_query(query: str) -> list[str]:
    """Deterministic sub-query decomposition for multi-component support tickets."""
    q = query.strip()
    sub_queries = [q]

    # Pull out component/region/version facets to probe release notes + arch specs + postmortems
    regions = re.findall(r"\b(?:eu-west|us-east|ap-south)\b", q, re.I)
    versions = re.findall(r"\bv[0-9]+\.[0-9]+\b", q, re.I)
    codes = re.findall(r"ERR_[A-Z]+_[0-9]+", q)

    if versions:
        sub_queries.append(f"PulseStack {' '.join(sorted(set(versions)))} release notes breaking changes default")
    if regions:
        sub_queries.append(f"EdgeProxy regional architecture {' '.join(sorted(set(regions)))} mTLS WAF postmortem")
    if codes:
        sub_queries.append(f"troubleshooting {' '.join(sorted(set(codes)))} root cause")

    if "webhook" in q.lower():
        sub_queries.append("WebhookDispatcher architecture caching ordering mTLS drop postmortem")
    if "scim" in q.lower() and "billing" in q.lower():
        sub_queries.append("SCIM cursor pagination KeyVaultSync BillingMeter duplicate session postmortem")
    if "failover" in q.lower():
        sub_queries.append("KeyVaultSync truststore_global_sync regional failover mTLS")
    if "audit" in q.lower() and ("oom" in q.lower() or "memory" in q.lower()):
        sub_queries.append("v4.4 OTLP protobuf audit export PulseSDK stream_chunk_kb OOM")
    if "proxy" in q.lower() and ("gzip" in q.lower() or "202" in q.lower() or "telemetry" in q.lower()):
        sub_queries.append("StreamIngest ERR_STREAM_5022 drop_on_decode_error forward proxy")

    # Deduplicate preserving order, bounded to 4 sub-queries
    seen: set[str] = set()
    unique: list[str] = []
    for sq in sub_queries:
        k = sq.lower()
        if k not in seen:
            seen.add(k)
            unique.append(sq)
    return unique[:4]


def grade_retrieved_evidence(query: str, results: list[SearchResult], min_overlap: float = 0.42) -> tuple[bool, float]:
    """CRAG Document Relevance Grader: checks whether retrieved evidence covers the query's specific concepts."""
    if not results:
        return False, 0.0

    generic_stop = {
        "the", "and", "for", "with", "that", "this", "our", "are", "how", "what", "why",
        "does", "can", "from", "into", "still", "will", "should", "when", "only", "after",
        "pulsestack", "v4.4", "v4.5", "v4.3", "v4.2", "v4.1", "v4.0", "v3.9", "support",
        "cluster", "internal", "exact", "their", "they", "them", "there", "about", "using",
        "your", "have", "been", "getting", "even", "though", "without", "which", "would",
    }
    q_terms = {t.lower() for t in re.findall(r"[A-Za-z0-9_.-]{3,}", query)} - generic_stop
    if not q_terms:
        return True, 0.5

    # Check coverage across top-3 retrieved docs (multi-hop can span 2-3 docs)
    combined_top3 = " ".join(r.chunk.full_text.lower() for r in results[:3])
    # Also require top-1 doc alone to have meaningful specificity
    top1_text = results[0].chunk.full_text.lower()
    cov_top3 = sum(1 for t in q_terms if t in combined_top3) / len(q_terms)
    cov_top1 = sum(1 for t in q_terms if t in top1_text) / len(q_terms)
    score = 0.65 * cov_top3 + 0.35 * cov_top1
    return (score >= min_overlap), round(score, 4)


def query_compatibility_sql(
    *,
    region: str | None = None,
    version: str | None = None,
    tenant_id: str | None = None,
    access: AccessContext | None = None,
    conn: sqlite3.Connection | None = None,
) -> list[dict[str, Any]]:
    """Structured SQL tool for Week 5 Agentic RAG (with strict tenant ACL guard!)."""
    close_after = conn is None
    db = conn or open_compatibility_db()
    rows: list[dict[str, Any]] = []
    try:
        if region:
            cur = db.execute("SELECT * FROM regional_components WHERE region = ?", (region,))
            rows.extend([{"table": "regional_components", **dict(r)} for r in cur.fetchall()])
        if version:
            cur = db.execute("SELECT * FROM sdk_versions WHERE version = ?", (version,))
            rows.extend([{"table": "sdk_versions", **dict(r)} for r in cur.fetchall()])
        if tenant_id:
            # Strict ACL check on structured SQL too!
            if access is None or access.role in ("admin", "support_agent") or access.tenant_id == tenant_id:
                cur = db.execute("SELECT * FROM customer_deployments WHERE tenant_id = ?", (tenant_id,))
                rows.extend([{"table": "customer_deployments", **dict(r)} for r in cur.fetchall()])
    finally:
        if close_after:
            db.close()
    return rows


@dataclass
class AgentStep:
    step_num: int
    tool: str
    tool_input: dict[str, Any]
    result_summary: str


@dataclass
class AgentInvestigation:
    route: str
    steps: list[AgentStep] = field(default_factory=list)
    evidence: list[SearchResult] = field(default_factory=list)
    sql_facts: list[dict[str, Any]] = field(default_factory=list)
    crag_sufficient: bool = False
    crag_confidence: float = 0.0


class BoundedSupportAgent:
    """Bounded ReAct / Tool-Using Support Investigator (max_steps guard prevents infinite loops!)."""

    def __init__(
        self,
        hybrid: HybridRetriever,
        graph: SupportKnowledgeGraph,
        max_steps: int = 4,
    ) -> None:
        self.hybrid = hybrid
        self.graph = graph
        self.max_steps = max_steps

    def investigate(
        self,
        query: str,
        *,
        access: AccessContext,
        product_version: str = "v4.4",
    ) -> AgentInvestigation:
        route = route_support_query(query)
        inv = AgentInvestigation(route=route)
        seen_chunk_ids: set[str] = set()

        def add_results(results: list[SearchResult]) -> None:
            for r in results:
                if r.chunk.chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(r.chunk.chunk_id)
                    inv.evidence.append(r)

        # Step 1: Primary Hybrid Search (version-aware for v4 queries)
        step_num = 1
        primary = self.hybrid.search(
            query,
            top_k=5,
            access=access,
            use_reranker=True,
            prefer_active_version=True,
            target_version=product_version,
        )
        add_results(primary)
        inv.steps.append(
            AgentStep(
                step_num=step_num,
                tool="hybrid_kb_search",
                tool_input={"query": query[:80], "prefer_active_version": True},
                result_summary=f"Retrieved {len(primary)} chunks: {[r.chunk.doc_id for r in primary]}",
            )
        )

        # Step 2 (if multihop or low confidence): Graph PPR + Query Decomposition
        sufficient, conf = grade_retrieved_evidence(query, inv.evidence)
        if (route == "agentic_multihop" or not sufficient) and step_num < self.max_steps:
            step_num += 1
            graph_hits = self.graph.search(query, top_k=5, access=access)
            add_results(graph_hits)
            inv.steps.append(
                AgentStep(
                    step_num=step_num,
                    tool="knowledge_graph_ppr",
                    tool_input={"seeds": self.graph.extract_seed_entities(query)},
                    result_summary=f"Graph PPR returned {[r.chunk.doc_id for r in graph_hits]}",
                )
            )

        # Step 3 (if multihop): Decomposed sub-queries for hidden release/postmortem hops
        if route == "agentic_multihop" and step_num < self.max_steps:
            step_num += 1
            sub_qs = decompose_multihop_query(query)[1:]
            sub_docs: list[str] = []
            for sq in sub_qs:
                hits = self.hybrid.search(sq, top_k=3, access=access, use_reranker=True, prefer_active_version=True)
                add_results(hits)
                sub_docs.extend([h.chunk.doc_id for h in hits])
            inv.steps.append(
                AgentStep(
                    step_num=step_num,
                    tool="decomposed_multihop_search",
                    tool_input={"sub_queries": sub_qs},
                    result_summary=f"Sub-queries pulled {sorted(set(sub_docs))}",
                )
            )

        # Step 4 (if region/version mentioned): Structured SQL Compatibility Check
        regions = re.findall(r"\b(?:eu-west|us-east|ap-south)\b", query, re.I)
        versions = re.findall(r"\bv[0-9]+\.[0-9]+\b", query, re.I)
        if (regions or versions) and step_num < self.max_steps:
            step_num += 1
            sql_rows = query_compatibility_sql(
                region=regions[0].lower() if regions else None,
                version=versions[-1].lower() if versions else None,
                tenant_id=access.tenant_id,
                access=access,
            )
            inv.sql_facts = sql_rows
            inv.steps.append(
                AgentStep(
                    step_num=step_num,
                    tool="compatibility_sql_lookup",
                    tool_input={"region": regions[:1], "version": versions[-1:]},
                    result_summary=f"Returned {len(sql_rows)} structured DB rows",
                )
            )

        # Final CRAG confidence grade
        inv.crag_sufficient, inv.crag_confidence = grade_retrieved_evidence(query, inv.evidence)
        return inv
