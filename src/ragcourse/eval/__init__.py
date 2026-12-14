"""Evaluation metrics and stratified benchmark harness for PulseStack RAG."""

from ragcourse.eval.harness import EvalHarness, EvalRunResult, PipelineOutput, QueryEvalResult
from ragcourse.eval.metrics import (
    abstention_metrics,
    citation_precision,
    cohens_kappa,
    fact_coverage,
    forbidden_fact_violations,
    is_abstention_response,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)

__all__ = [
    "EvalHarness",
    "EvalRunResult",
    "PipelineOutput",
    "QueryEvalResult",
    "abstention_metrics",
    "citation_precision",
    "cohens_kappa",
    "fact_coverage",
    "forbidden_fact_violations",
    "is_abstention_response",
    "mrr",
    "ndcg_at_k",
    "precision_at_k",
    "recall_at_k",
]
