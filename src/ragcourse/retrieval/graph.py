"""Knowledge Graph & HippoRAG-style Personalized PageRank (PPR) for non-linear multihop retrieval."""

from __future__ import annotations

import re
from collections import defaultdict

from ragcourse.corpus import AccessContext, Chunk, SupportDocument
from ragcourse.retrieval.vector import SearchResult

# Canonical alias table demonstrating entity resolution (Week 4 Debug Challenge!)
_ENTITY_ALIASES: dict[str, str] = {
    "edge proxy": "EdgeProxy",
    "edge-proxy": "EdgeProxy",
    "edgeproxy": "EdgeProxy",
    "edgeproxy v4": "EdgeProxy",
    "webhook dispatcher": "WebhookDispatcher",
    "webhook-dispatcher": "WebhookDispatcher",
    "webhookdispatcher": "WebhookDispatcher",
    "auth gateway": "AuthGateway",
    "auth-gateway": "AuthGateway",
    "authgateway": "AuthGateway",
    "stream ingest": "StreamIngest",
    "stream-ingest": "StreamIngest",
    "streamingest": "StreamIngest",
    "keyvault sync": "KeyVaultSync",
    "keyvault-sync": "KeyVaultSync",
    "keyvaultsync": "KeyVaultSync",
    "billing meter": "BillingMeter",
    "billing-meter": "BillingMeter",
    "billingmeter": "BillingMeter",
    "pulse sdk": "PulseSDK",
    "pulse-sdk": "PulseSDK",
    "pulsesdk": "PulseSDK",
    "pulsesdk v4.4": "PulseSDK",
    "mtls terminator v2": "mTLS-Terminator-v2",
    "mtls-terminator-v2": "mTLS-Terminator-v2",
    "mtls terminator v3": "mTLS-Terminator-v3",
    "mtls-terminator-v3": "mTLS-Terminator-v3",
    "http/2": "http2_keepalive_sec",
    "http2": "http2_keepalive_sec",
    "eu west": "eu-west",
    "eu-west": "eu-west",
    "us east": "us-east",
    "us-east": "us-east",
    "ap south": "ap-south",
    "ap-south": "ap-south",
    "mtls": "mtls_verify",
    "zstd": "zstd",
    "otlp": "otlp_protobuf",
    "protobuf": "otlp_protobuf",
    "scim": "scim_pagination_mode",
    "token bucket": "token_bucket_v2",
    "token_bucket_v2": "token_bucket_v2",
    "failover": "truststore_global_sync",
    "truststore": "truststore_global_sync",
    "429": "ERR_INGEST_4291",
    "workspace isolation": "workspace_isolation_mode",
    "staging": "workspace_isolation_mode",
    "fifo": "strict_fifo_pause_on_drain",
    "ordering": "strict_fifo_pause_on_drain",
    "forward proxy": "ERR_STREAM_5022",
    "gzip": "ERR_STREAM_5022",
}


def canonicalize_entity(raw: str, enable_resolution: bool = True) -> str:
    """Resolve surface variants (e.g., 'edge proxy', 'Edge-Proxy') to a single canonical graph node."""
    cleaned = raw.strip()
    if not enable_resolution:
        return cleaned
    key = re.sub(r"\s+", " ", cleaned.lower())
    return _ENTITY_ALIASES.get(key, cleaned)


class SupportKnowledgeGraph:
    """Bipartite Entity <-> Document + Entity <-> Entity Knowledge Graph with Personalized PageRank.

    Inspired by HippoRAG (Gutiérrez et al., 2024/2025): instead of expensive LLM calls at every
    graph hop, runs fast Personalized PageRank (PPR) seeded from query entities to pull in
    2-to-4-hop connected release notes, architecture specs, and incident postmortems in one pass.
    """

    def __init__(self, enable_entity_resolution: bool = True) -> None:
        self.enable_entity_resolution = enable_entity_resolution
        self.adj: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        self.docs_by_id: dict[str, SupportDocument] = {}
        self.entity_nodes: set[str] = set()
        self.doc_nodes: set[str] = set()

    def build_from_documents(self, docs: list[SupportDocument]) -> None:
        self.adj.clear()
        self.docs_by_id.clear()
        self.entity_nodes.clear()
        self.doc_nodes.clear()

        for doc in docs:
            if doc.is_tombstoned:
                continue
            self.docs_by_id[doc.doc_id] = doc
            d_node = f"doc:{doc.doc_id}"
            self.doc_nodes.add(d_node)

            raw_entities = list(doc.entities) + list(doc.error_codes)
            if doc.component and doc.component != "general":
                raw_entities.append(doc.component)
            if doc.region and doc.region != "global":
                raw_entities.append(doc.region)
            if doc.product_version:
                raw_entities.append(doc.product_version)

            canon_entities = sorted(
                {canonicalize_entity(e, self.enable_entity_resolution) for e in raw_entities if e}
            )
            for ent in canon_entities:
                e_node = f"ent:{ent}"
                self.entity_nodes.add(e_node)
                # Bidirectional entity <-> document edge
                self.adj[e_node][d_node] += 1.0
                self.adj[d_node][e_node] += 1.0

            # Entity <-> Entity co-occurrence edges within the same document
            for i, e1 in enumerate(canon_entities):
                n1 = f"ent:{e1}"
                for e2 in canon_entities[i + 1 :]:
                    n2 = f"ent:{e2}"
                    self.adj[n1][n2] += 0.6
                    self.adj[n2][n1] += 0.6

    def extract_seed_entities(self, query: str) -> list[str]:
        """Identify canonical entity nodes mentioned in a user support query."""
        q_lower = query.lower()
        found: set[str] = set()

        # 1. Exact alias dictionary matches
        if self.enable_entity_resolution:
            for alias, canon in _ENTITY_ALIASES.items():
                if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", q_lower):
                    if f"ent:{canon}" in self.entity_nodes:
                        found.add(canon)

        # 2. Direct entity node substring/token match (e.g., error codes, version numbers, doc IDs)
        for e_node in self.entity_nodes:
            ent = e_node[4:]
            if len(ent) >= 3 and ent.lower() in q_lower:
                found.add(ent)

        # 3. Version tokens like v4.4, v4.5
        for ver in re.findall(r"\bv[0-9]+\.[0-9]+\b", q_lower):
            if f"ent:{ver}" in self.entity_nodes:
                found.add(ver)

        return sorted(found)

    def personalized_pagerank(
        self,
        seed_entities: list[str],
        *,
        alpha: float = 0.25,
        iterations: int = 25,
    ) -> dict[str, float]:
        """Compute Personalized PageRank over the Knowledge Graph via power iteration."""
        seed_nodes = [f"ent:{e}" for e in seed_entities if f"ent:{e}" in self.adj]
        if not seed_nodes:
            return {}

        all_nodes = list(self.adj.keys())
        restart_weight = 1.0 / len(seed_nodes)
        seed_vec = {n: (restart_weight if n in seed_nodes else 0.0) for n in all_nodes}
        ranks = dict(seed_vec)

        # Precompute outgoing weight totals
        out_sums = {n: sum(nbrs.values()) for n, nbrs in self.adj.items()}

        for _ in range(iterations):
            next_ranks = {n: alpha * seed_vec[n] for n in all_nodes}
            for u, r_u in ranks.items():
                if r_u == 0.0:
                    continue
                total_w = out_sums.get(u, 0.0)
                if total_w == 0.0:
                    continue
                flow = (1.0 - alpha) * r_u / total_w
                for v, w in self.adj[u].items():
                    next_ranks[v] += flow * w
            ranks = next_ranks

        return ranks

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        access: AccessContext | None = None,
        alpha: float = 0.25,
    ) -> list[SearchResult]:
        """Retrieve multi-hop connected documents using HippoRAG-style PPR with ACL enforcement."""
        seeds = self.extract_seed_entities(query)
        if not seeds:
            return []

        ranks = self.personalized_pagerank(seeds, alpha=alpha)
        scored: list[SearchResult] = []
        for d_node in self.doc_nodes:
            doc_id = d_node[4:]
            doc = self.docs_by_id[doc_id]
            if access is not None and not access.can_access(doc):
                continue
            score = ranks.get(d_node, 0.0)
            if score > 0.0:
                ch = Chunk(
                    chunk_id=f"{doc.doc_id}#graph",
                    doc_id=doc.doc_id,
                    text=doc.content,
                    metadata={**doc.to_metadata(), "seed_entities": seeds},
                )
                scored.append(SearchResult(chunk=ch, score=round(score, 6), source="graph_ppr"))

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]

    def stats(self) -> dict[str, int]:
        edge_count = sum(len(nbrs) for nbrs in self.adj.values()) // 2
        return {
            "entity_nodes": len(self.entity_nodes),
            "doc_nodes": len(self.doc_nodes),
            "undirected_edges": edge_count,
        }
