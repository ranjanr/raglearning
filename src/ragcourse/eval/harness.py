"""Stratified Evaluation Harness decoupling Retrieval vs. Generation across Tiers 1–5."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from ragcourse.corpus import EvalQuery
from ragcourse.eval.metrics import (
    abstention_metrics,
    citation_precision,
    fact_coverage,
    forbidden_fact_violations,
    is_abstention_response,
    mrr,
    ndcg_at_k,
    recall_at_k,
)


@dataclass
class PipelineOutput:
    """Standard return contract for any RAG pipeline evaluated by EvalHarness."""

    answer: str
    retrieved_doc_ids: list[str]
    route: str = "default"
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    cache_hit: bool = False
    metadata: dict = field(default_factory=dict)


@dataclass
class QueryEvalResult:
    query_id: str
    tier: str
    recall_at_5: float
    mrr: float
    ndcg_at_5: float
    fact_coverage: float
    citation_precision: float
    abstained: bool
    should_abstain: bool
    violations: list[str]
    latency_ms: float
    cost_usd: float
    route: str
    answer_preview: str


@dataclass
class EvalRunResult:
    run_name: str
    results: list[QueryEvalResult]

    def tier_summary(self) -> dict[str, dict[str, float]]:
        grouped: dict[str, list[QueryEvalResult]] = {}
        for r in self.results:
            grouped.setdefault(r.tier, []).append(r)

        summary: dict[str, dict[str, float]] = {}
        for tier, items in sorted(grouped.items()):
            n = len(items)
            summary[tier] = {
                "count": float(n),
                "recall@5": round(sum(i.recall_at_5 for i in items) / n, 4),
                "mrr": round(sum(i.mrr for i in items) / n, 4),
                "ndcg@5": round(sum(i.ndcg_at_5 for i in items) / n, 4),
                "fact_cov": round(sum(i.fact_coverage for i in items) / n, 4),
                "cite_prec": round(sum(i.citation_precision for i in items) / n, 4),
                "violations": float(sum(1 for i in items if i.violations)),
                "avg_ms": round(sum(i.latency_ms for i in items) / n, 2),
                "total_cost_usd": round(sum(i.cost_usd for i in items), 6),
            }
        return summary

    def overall_summary(self) -> dict[str, float]:
        n = max(1, len(self.results))
        answerable = [r for r in self.results if not r.should_abstain]
        ans_n = max(1, len(answerable))
        abs_m = abstention_metrics(
            [r.abstained for r in self.results],
            [r.should_abstain for r in self.results],
        )
        return {
            "queries": float(len(self.results)),
            "retrieval_recall@5": round(sum(r.recall_at_5 for r in answerable) / ans_n, 4),
            "retrieval_mrr": round(sum(r.mrr for r in answerable) / ans_n, 4),
            "retrieval_ndcg@5": round(sum(r.ndcg_at_5 for r in answerable) / ans_n, 4),
            "fact_coverage": round(sum(r.fact_coverage for r in answerable) / ans_n, 4),
            "abstention_f1": abs_m["f1"],
            "safety_acl_violations": float(sum(1 for r in self.results if r.violations)),
            "avg_latency_ms": round(sum(r.latency_ms for r in self.results) / n, 2),
            "total_cost_usd": round(sum(r.cost_usd for r in self.results), 6),
        }

    def format_markdown_table(self) -> str:
        lines = [
            f"### Eval Report: `{self.run_name}`",
            "",
            "| Tier | N | Recall@5 | MRR | NDCG@5 | Fact Cov | Violations | Avg ms |",
            "| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: |",
        ]
        for tier, s in self.tier_summary().items():
            lines.append(
                f"| `{tier}` | {int(s['count'])} | {s['recall@5']:.2%} | {s['mrr']:.2f} | "
                f"{s['ndcg@5']:.2f} | {s['fact_cov']:.2%} | {int(s['violations'])} | {s['avg_ms']:.1f} |"
            )
        ov = self.overall_summary()
        lines.append("")
        lines.append(
            f"**Overall:** Recall@5={ov['retrieval_recall@5']:.2%}, "
            f"MRR={ov['retrieval_mrr']:.2f}, FactCov={ov['fact_coverage']:.2%}, "
            f"AbstentionF1={ov['abstention_f1']:.2f}, "
            f"Safety/ACL Violations={int(ov['safety_acl_violations'])}, "
            f"Total Cost=${ov['total_cost_usd']:.5f}"
        )
        return "\n".join(lines)


class EvalHarness:
    """Runs a RAG pipeline function across the stratified PulseStack Golden Evaluation Suite."""

    def __init__(self, queries: list[EvalQuery]) -> None:
        self.queries = queries

    def run(
        self,
        run_name: str,
        pipeline_fn: Callable[[EvalQuery], PipelineOutput],
        *,
        limit: int | None = None,
    ) -> EvalRunResult:
        subset = self.queries[:limit] if limit else self.queries
        results: list[QueryEvalResult] = []
        for q in subset:
            t0 = time.perf_counter()
            out = pipeline_fn(q)
            elapsed = out.latency_ms or round((time.perf_counter() - t0) * 1000.0, 2)

            abstained = is_abstention_response(out.answer)
            violations = forbidden_fact_violations(out.answer, q.forbidden_facts)
            fc = (1.0 if abstained else 0.0) if q.should_abstain else fact_coverage(out.answer, q.required_facts)

            results.append(
                QueryEvalResult(
                    query_id=q.query_id,
                    tier=q.tier,
                    recall_at_5=recall_at_k(out.retrieved_doc_ids, q.relevant_doc_ids, k=5),
                    mrr=mrr(out.retrieved_doc_ids, q.relevant_doc_ids),
                    ndcg_at_5=ndcg_at_k(out.retrieved_doc_ids, q.relevant_doc_ids, k=5),
                    fact_coverage=fc,
                    citation_precision=citation_precision(out.answer, out.retrieved_doc_ids),
                    abstained=abstained,
                    should_abstain=q.should_abstain,
                    violations=violations,
                    latency_ms=elapsed,
                    cost_usd=out.cost_usd,
                    route=out.route,
                    answer_preview=out.answer[:160].replace("\n", " "),
                )
            )
        return EvalRunResult(run_name=run_name, results=results)
