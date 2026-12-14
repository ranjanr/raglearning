"""Lightweight OpenTelemetry-compatible tracing and latency/cost profiling for RAG stages."""

from __future__ import annotations

import json
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class Span:
    """A single timed stage in a RAG pipeline execution (e.g., retrieve, rerank, generate)."""

    trace_id: str
    span_id: str
    name: str
    start_ns: int
    end_ns: int = 0
    parent_span_id: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    error: str | None = None

    @property
    def duration_ms(self) -> float:
        if self.end_ns <= self.start_ns:
            return 0.0
        return round((self.end_ns - self.start_ns) / 1_000_000.0, 3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "error": self.error,
            "attributes": self.attributes,
        }


class TraceRecorder:
    """In-memory structured trace recorder with optional OpenTelemetry forwarding."""

    def __init__(self, service_name: str = "pulsestack-support-rag") -> None:
        self.service_name = service_name
        self.spans: list[Span] = []
        self._stack: list[Span] = []
        self._otel_tracer = self._try_init_otel(service_name)

    @staticmethod
    def _try_init_otel(service_name: str) -> Any:
        try:
            from opentelemetry import trace  # type: ignore

            return trace.get_tracer(service_name)
        except ImportError:
            return None

    @contextmanager
    def span(self, name: str, **attributes: Any) -> Iterator[Span]:
        parent = self._stack[-1] if self._stack else None
        trace_id = parent.trace_id if parent else uuid.uuid4().hex[:16]
        s = Span(
            trace_id=trace_id,
            span_id=uuid.uuid4().hex[:8],
            parent_span_id=parent.span_id if parent else None,
            name=name,
            start_ns=time.perf_counter_ns(),
            attributes=dict(attributes),
        )
        self._stack.append(s)
        try:
            yield s
        except Exception as exc:
            s.status = "error"
            s.error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            s.end_ns = time.perf_counter_ns()
            self._stack.pop()
            self.spans.append(s)

    def summary_by_stage(self) -> dict[str, dict[str, float]]:
        grouped: dict[str, list[float]] = {}
        for s in self.spans:
            grouped.setdefault(s.name, []).append(s.duration_ms)
        report: dict[str, dict[str, float]] = {}
        for name, vals in grouped.items():
            ordered = sorted(vals)
            p95_idx = min(len(ordered) - 1, int(0.95 * len(ordered)))
            report[name] = {
                "count": float(len(vals)),
                "avg_ms": round(sum(vals) / len(vals), 3),
                "p95_ms": round(ordered[p95_idx], 3),
                "total_ms": round(sum(vals), 3),
            }
        return report

    def to_json(self) -> str:
        return json.dumps([s.to_dict() for s in self.spans], indent=2)

    def clear(self) -> None:
        self.spans.clear()
        self._stack.clear()
