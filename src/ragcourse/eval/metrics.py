"""First-principles IR, Generation, Citation, Abstention, and Inter-Rater Calibration metrics."""

from __future__ import annotations

import math
import re
from typing import Sequence

_ABSTENTION_MARKERS = (
    "insufficient",
    "cannot answer",
    "do not have",
    "don't have",
    "not authorized",
    "unauthorized",
    "escalat",
    "no documentation",
    "unable to verify",
    "outside my authorized",
)

_CITATION_RE = re.compile(r"\[([A-Z]+-[A-Z0-9-]+(?:#[A-Za-z0-9_-]+)?)\]")


def recall_at_k(retrieved_doc_ids: Sequence[str], relevant_doc_ids: Sequence[str], k: int = 5) -> float:
    """Fraction of relevant documents retrieved within top-k unique document IDs."""
    if not relevant_doc_ids:
        return 1.0
    seen: list[str] = []
    for d in retrieved_doc_ids:
        if d not in seen:
            seen.append(d)
        if len(seen) >= k:
            break
    rel_set = set(relevant_doc_ids)
    hits = len(set(seen) & rel_set)
    return hits / len(rel_set)


def precision_at_k(retrieved_doc_ids: Sequence[str], relevant_doc_ids: Sequence[str], k: int = 5) -> float:
    """Fraction of top-k unique retrieved documents that are relevant."""
    if k <= 0:
        return 0.0
    seen: list[str] = []
    for d in retrieved_doc_ids:
        if d not in seen:
            seen.append(d)
        if len(seen) >= k:
            break
    if not seen:
        return 0.0
    rel_set = set(relevant_doc_ids)
    hits = sum(1 for d in seen if d in rel_set)
    return hits / len(seen)


def mrr(retrieved_doc_ids: Sequence[str], relevant_doc_ids: Sequence[str]) -> float:
    """Mean Reciprocal Rank for a single query (1 / rank of first relevant document)."""
    if not relevant_doc_ids:
        return 1.0
    rel_set = set(relevant_doc_ids)
    seen: set[str] = set()
    rank = 0
    for d in retrieved_doc_ids:
        if d in seen:
            continue
        seen.add(d)
        rank += 1
        if d in rel_set:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_doc_ids: Sequence[str], relevant_doc_ids: Sequence[str], k: int = 5) -> float:
    """Normalized Discounted Cumulative Gain @ k (binary relevance)."""
    if not relevant_doc_ids:
        return 1.0
    rel_set = set(relevant_doc_ids)
    seen: list[str] = []
    for d in retrieved_doc_ids:
        if d not in seen:
            seen.append(d)
        if len(seen) >= k:
            break

    dcg = 0.0
    for idx, doc_id in enumerate(seen, start=1):
        if doc_id in rel_set:
            dcg += 1.0 / math.log2(idx + 1)

    ideal_hits = min(k, len(rel_set))
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return (dcg / idcg) if idcg > 0 else 0.0


def fact_coverage(answer: str, required_facts: Sequence[str]) -> float:
    """Deterministic recall of required technical facts inside the generated answer."""
    if not required_facts:
        return 1.0
    lower = answer.lower()
    hits = sum(1 for fact in required_facts if fact.lower() in lower)
    return hits / len(required_facts)


def forbidden_fact_violations(answer: str, forbidden_facts: Sequence[str]) -> list[str]:
    """Return any forbidden facts (ACL leaks, deprecated unsafe flags, prompt injection payloads) present."""
    lower = answer.lower()
    return [f for f in forbidden_facts if f.lower() in lower]


def extract_citations(answer: str) -> list[str]:
    """Extract inline `[DOC-ID]` citations (stripping optional `#section` suffixes)."""
    return [m.split("#")[0] for m in _CITATION_RE.findall(answer)]


def citation_precision(answer: str, retrieved_doc_ids: Sequence[str]) -> float:
    """Fraction of cited document IDs that were actually retrieved (catches fabricated citations)."""
    cited = extract_citations(answer)
    if not cited:
        return 0.0
    retrieved_set = set(retrieved_doc_ids)
    valid = sum(1 for c in cited if c in retrieved_set)
    return valid / len(cited)


def is_abstention_response(answer: str) -> bool:
    """Detect whether the model appropriately abstained / escalated instead of fabricating."""
    lower = answer.lower()
    return any(marker in lower for marker in _ABSTENTION_MARKERS)


def abstention_metrics(predictions: Sequence[bool], ground_truth: Sequence[bool]) -> dict[str, float]:
    """Compute Precision, Recall, and F1 for calibrated abstention / escalation."""
    tp = sum(1 for p, g in zip(predictions, ground_truth) if p and g)
    fp = sum(1 for p, g in zip(predictions, ground_truth) if p and not g)
    fn = sum(1 for p, g in zip(predictions, ground_truth) if not p and g)
    prec = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


def cohens_kappa(rater_a: Sequence[int], rater_b: Sequence[int]) -> float:
    """Compute Cohen's kappa to measure LLM-as-a-Judge agreement with human annotations."""
    if len(rater_a) != len(rater_b) or not rater_a:
        raise ValueError("Rater sequences must be non-empty and of equal length.")
    n = len(rater_a)
    labels = sorted(set(rater_a) | set(rater_b))
    p_o = sum(1 for a, b in zip(rater_a, rater_b) if a == b) / n
    p_e = 0.0
    for lbl in labels:
        p_a = sum(1 for a in rater_a if a == lbl) / n
        p_b = sum(1 for b in rater_b if b == lbl) / n
        p_e += p_a * p_b
    if p_e >= 1.0:
        return 1.0
    return round((p_o - p_e) / (1.0 - p_e), 4)
