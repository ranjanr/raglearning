#!/usr/bin/env python3
"""Week 5 Runnable Local MCP (Model Context Protocol) Server for PulseStack Support Tools.

Exposes three ACL-enforced retrieval & diagnostic tools over MCP stdio transport:
  1. `search_pulsestack_kb`     — Hybrid BM25 + Dense Vector + Rerank search
  2. `traverse_incident_graph`  — HippoRAG Personalized PageRank multihop graph search
  3. `lookup_compatibility_db`  — Parameterized SQLite lookup on versions, regions & deployments

Usage:
  - As a standalone Python module (import tools directly in notebooks / tests without needing `mcp`)
  - As a live MCP server (requires `pip install -e ".[agentic]"`):
        python weeks/week-05-agentic-rag-workflows/mcp_support_server.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from ragcourse.agent import query_compatibility_sql
from ragcourse.corpus import AccessContext, load_documents
from ragcourse.retrieval import (
    BM25Index,
    HybridRetriever,
    SimpleCrossEncoderReranker,
    SupportKnowledgeGraph,
    VectorIndex,
    add_contextual_prefixes,
    chunk_structure_aware,
)

# Lazily initialized shared retrieval engines
_HYBRID: HybridRetriever | None = None
_GRAPH: SupportKnowledgeGraph | None = None


def _ensure_indexes() -> tuple[HybridRetriever, SupportKnowledgeGraph]:
    global _HYBRID, _GRAPH
    if _HYBRID is None or _GRAPH is None:
        docs = load_documents(include_tombstoned=False)
        docs_by_id = {d.doc_id: d for d in docs}
        chunks = add_contextual_prefixes(chunk_structure_aware(docs, max_chars=900), docs_by_id)
        _HYBRID = HybridRetriever(BM25Index(), VectorIndex(), SimpleCrossEncoderReranker())
        _HYBRID.index(chunks)
        _GRAPH = SupportKnowledgeGraph(enable_entity_resolution=True)
        _GRAPH.build_from_documents(docs)
    return _HYBRID, _GRAPH


def search_pulsestack_kb(
    query: str,
    role: str = "customer",
    tenant_id: str | None = "acme",
    product_version: str = "v4.4",
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """MCP Tool 1: ACL-enforced Hybrid KB + Reranker Search."""
    hybrid, _ = _ensure_indexes()
    access = AccessContext(role=role, tenant_id=tenant_id)
    hits = hybrid.search(
        query,
        top_k=top_k,
        access=access,
        use_reranker=True,
        prefer_active_version=True,
        target_version=product_version,
    )
    return [
        {
            "doc_id": h.chunk.doc_id,
            "chunk_id": h.chunk.chunk_id,
            "score": h.score,
            "version": h.chunk.metadata.get("product_version"),
            "snippet": h.chunk.text[:400],
        }
        for h in hits
    ]


def traverse_incident_graph(
    query: str,
    role: str = "customer",
    tenant_id: str | None = "acme",
    top_k: int = 5,
) -> dict[str, Any]:
    """MCP Tool 2: ACL-enforced HippoRAG Personalized PageRank Multihop Graph Traversal."""
    _, graph = _ensure_indexes()
    access = AccessContext(role=role, tenant_id=tenant_id)
    seeds = graph.extract_seed_entities(query)
    hits = graph.search(query, top_k=top_k, access=access)
    return {
        "seed_entities": seeds,
        "documents": [
            {
                "doc_id": h.chunk.doc_id,
                "ppr_score": h.score,
                "title": h.chunk.metadata.get("title"),
                "doc_type": h.chunk.metadata.get("doc_type"),
            }
            for h in hits
        ],
    }


def lookup_compatibility_db(
    region: str | None = None,
    version: str | None = None,
    tenant_id: str | None = None,
    caller_role: str = "customer",
    caller_tenant: str | None = "acme",
) -> list[dict[str, Any]]:
    """MCP Tool 3: ACL-enforced SQLite lookup for SDK versions, regional proxies & tenant configs."""
    access = AccessContext(role=caller_role, tenant_id=caller_tenant)
    return query_compatibility_sql(
        region=region,
        version=version,
        tenant_id=tenant_id,
        access=access,
    )


def run_mcp_stdio_server() -> None:
    """Start the FastMCP stdio server if the `mcp` package is installed."""
    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore
    except ImportError as exc:
        raise SystemExit(
            "The `mcp` package is not installed. Run `pip install -e \".[agentic]\"` to serve via stdio."
        ) from exc

    mcp = FastMCP("pulsestack-support-rag")
    mcp.tool()(search_pulsestack_kb)
    mcp.tool()(traverse_incident_graph)
    mcp.tool()(lookup_compatibility_db)
    mcp.run()


if __name__ == "__main__":
    if "--demo" in sys.argv:
        print(json.dumps(traverse_incident_graph("eu-west mTLS PulseSDK v4.4 webhook drop"), indent=2))
        print(json.dumps(lookup_compatibility_db(region="eu-west", version="v4.4", tenant_id="acme", caller_tenant="acme"), indent=2))
    else:
        run_mcp_stdio_server()
