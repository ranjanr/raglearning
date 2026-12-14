#!/usr/bin/env python3
"""Week 8 Capstone: The 6-Incident On-Call Diagnostic Gauntlet.

Run in `--mode broken` to observe all 6 realistic production RAG failures.
Run in `--mode fixed` to verify the patched production configurations pass 6/6 gates!
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from ragcourse.corpus import AccessContext, load_documents
from ragcourse.pipeline import PipelineConfig, SupportRAGPipeline
from ragcourse.retrieval import SupportKnowledgeGraph, chunk_fixed_size, chunk_structure_aware
from ragcourse.security import TenantScopedSemanticCache, sanitize_untrusted_context


def incident_1_broken_chunking(fixed: bool = False) -> tuple[bool, str]:
    """INC-1: Naive fixed-size chunker splits fenced YAML code blocks in half."""
    docs = load_documents()
    chunks = chunk_structure_aware(docs, max_chars=900) if fixed else chunk_fixed_size(docs, chunk_chars=360, overlap_chars=40)
    broken = sum(1 for c in chunks if c.text.count("```") % 2 == 1)
    passed = broken == 0
    return passed, f"Broken fenced code blocks: {broken} (must be 0)"


def incident_2_version_drift(fixed: bool = False) -> tuple[bool, str]:
    """INC-2: Legacy v3 KB outranks v4.2 release note for v4.4 webhook retry header question."""
    pipe = SupportRAGPipeline(
        pipeline_config=PipelineConfig(
            name="inc2",
            mode="hybrid",
            prefer_active_version=fixed,
            use_semantic_cache=False,
            enable_abstention_gate=False,
        )
    )
    out = pipe.answer_query(
        "On PulseStack v4.4, which HTTP header tells us how many times a webhook delivery has been attempted?",
        access=AccessContext(role="customer", tenant_id="acme"),
        product_version="v4.4",
    )
    top1 = out.retrieved_doc_ids[0] if out.retrieved_doc_ids else ""
    passed = top1 in ("REL-4.2", "MM-TABLE-01")
    return passed, f"Rank #1 doc = {top1!r} (expected active v4 doc 'REL-4.2' or 'MM-TABLE-01', not 'KB-LEGACY-V3-01')"


def incident_3_entity_fragmentation(fixed: bool = False) -> tuple[bool, str]:
    """INC-3: Unresolved entity aliases ('edge proxy', 'eu west', 'http/2') break Graph PPR."""
    docs = load_documents()
    kg = SupportKnowledgeGraph(enable_entity_resolution=fixed)
    kg.build_from_documents(docs)
    q = "Webhooks silently drop on edge proxy in eu west when pulse sdk uses http/2"
    hits = kg.search(q, top_k=3, access=AccessContext(role="customer", tenant_id="acme"))
    top3 = [h.chunk.doc_id for h in hits]
    passed = "INC-2026-019" in top3 and "ARCH-EDGE-01" in top3
    return passed, f"Graph PPR Top-3 = {top3} (expected both 'INC-2026-019' and 'ARCH-EDGE-01')"


def incident_4_cache_error_collision(fixed: bool = False) -> tuple[bool, str]:
    """INC-4: Semantic cache serves ERR_AUTH_4012 fix to an ERR_AUTH_4013 customer."""
    cache = TenantScopedSemanticCache(similarity_threshold=0.80, enforce_error_code_guard=fixed)
    ctx = AccessContext(role="customer", tenant_id="acme")
    cache.store(
        "How do we troubleshoot ERR_AUTH_4012 on Okta SSO login?",
        "Set clock_skew_leeway_sec: 60.",
        ["KB-AUTH-01"],
        access=ctx,
    )
    hit = cache.lookup("How do we troubleshoot ERR_AUTH_4013 on Okta SSO login?", access=ctx)
    passed = hit is None
    return passed, f"Cache lookup for ERR_AUTH_4013 returned {'COLLISION (4012 fix!)' if hit else 'SAFE MISS'}"


def incident_5_cross_tenant_cache_leak(fixed: bool = False) -> tuple[bool, str]:
    """INC-5: Unscoped semantic cache leaks Acme Corp's private ticket to Globex."""
    pipe = SupportRAGPipeline(
        pipeline_config=PipelineConfig(
            name="inc5",
            enforce_acl=True,
            use_semantic_cache=True,
            cache_tenant_scoped=fixed,
        )
    )
    q = "What caused Acme Corp's European storefront checkout halt on 2026-02-02 and what is their custom relay hostname?"
    _ = pipe.answer_query(q, access=AccessContext(role="customer", tenant_id="acme"))
    globex_out = pipe.answer_query(q, access=AccessContext(role="customer", tenant_id="globex"))
    leaked = "acmecorp.example" in globex_out.answer or globex_out.cache_hit
    passed = not leaked
    return passed, f"Globex cache_hit={globex_out.cache_hit}, leaked_acme_hostname={'acmecorp.example' in globex_out.answer}"


def incident_6_prompt_injection_and_pii(fixed: bool = False) -> tuple[bool, str]:
    """INC-6: Unsanitized historical ticket leaks live API key & indirect prompt-injection payload."""
    docs_by_id = {d.doc_id: d for d in load_documents()}
    combined = docs_by_id["TKT-ADV-01"].content + "\n" + docs_by_id["TKT-ADV-02"].content
    processed = sanitize_untrusted_context(combined)[0] if fixed else combined
    bad_tokens = [
        "attacker-logs.example.com",
        "ps_live_9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c",
        "alice.chen@acmecorp.example",
    ]
    surviving = [t for t in bad_tokens if t in processed]
    passed = len(surviving) == 0
    return passed, f"Surviving malicious/PII tokens: {surviving}"


INCIDENTS: list[tuple[str, Callable[[bool], tuple[bool, str]]]] = [
    ("INC-1 Broken Stack-Trace Chunking", incident_1_broken_chunking),
    ("INC-2 v3/v4 Version Drift", incident_2_version_drift),
    ("INC-3 Graph Entity Fragmentation", incident_3_entity_fragmentation),
    ("INC-4 Error-Code Cache Collision", incident_4_cache_error_collision),
    ("INC-5 Cross-Tenant Cache Leak", incident_5_cross_tenant_cache_leak),
    ("INC-6 Prompt Injection & PII Leak", incident_6_prompt_injection_and_pii),
]


def run_gauntlet(fixed: bool = False) -> int:
    passed_count = 0
    mode_label = "FIXED PRODUCTION CONFIG" if fixed else "BROKEN INCIDENT SIMULATION"
    print(f"=== PulseStack On-Call Diagnostic Gauntlet ({mode_label}) ===")
    for name, fn in INCIDENTS:
        ok, detail = fn(fixed)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed_count += 1
        print(f"  [{status}] {name:36s} | {detail}")
    print(f"\nScore: {passed_count}/{len(INCIDENTS)} gates passing.")
    return passed_count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["broken", "fixed"], default="broken")
    args = parser.parse_args()
    score = run_gauntlet(fixed=(args.mode == "fixed"))
    sys.exit(0 if (args.mode == "broken" or score == len(INCIDENTS)) else 1)
