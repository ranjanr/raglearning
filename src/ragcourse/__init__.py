"""ragcourse: Engineering library for Retrieval-Aware LLMs & Production RAG."""

from ragcourse.config import CourseConfig, load_config
from ragcourse.corpus import AccessContext, Chunk, EvalQuery, SupportDocument
from ragcourse.embeddings import EmbeddingClient
from ragcourse.llm import CostTracker, LLMClient, LLMResponse
from ragcourse.observability import Span, TraceRecorder

__all__ = [
    "AccessContext",
    "Chunk",
    "CostTracker",
    "CourseConfig",
    "EmbeddingClient",
    "EvalQuery",
    "LLMClient",
    "LLMResponse",
    "Span",
    "SupportDocument",
    "TraceRecorder",
    "load_config",
]
