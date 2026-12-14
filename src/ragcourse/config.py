"""Provider-agnostic BYOK configuration and pricing tables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv as _load_dotenv
except ImportError:  # pragma: no cover
    _load_dotenv = None

# Approximate pricing in USD per 1M tokens (input, cached_input, output).
# Used for educational unit-economics & lab cost tracking.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float, float]] = {
    # OpenAI
    "gpt-4.1": (2.00, 0.50, 8.00),
    "gpt-4.1-mini": (0.40, 0.10, 1.60),
    "gpt-4o": (2.50, 1.25, 10.00),
    "gpt-4o-mini": (0.15, 0.075, 0.60),
    "text-embedding-3-small": (0.02, 0.02, 0.00),
    "text-embedding-3-large": (0.13, 0.13, 0.00),
    # Anthropic
    "claude-sonnet-4-5": (3.00, 0.30, 15.00),
    "claude-haiku-4-5": (0.80, 0.08, 4.00),
    "claude-3-5-sonnet-latest": (3.00, 0.30, 15.00),
    "claude-3-5-haiku-latest": (0.80, 0.08, 4.00),
    # Google Gemini
    "gemini-2.5-pro": (1.25, 0.31, 10.00),
    "gemini-2.5-flash": (0.15, 0.04, 0.60),
    "text-embedding-004": (0.01, 0.01, 0.00),
    # Local / Mock
    "mock-strong": (0.00, 0.00, 0.00),
    "mock-fast": (0.00, 0.00, 0.00),
    "local-hash": (0.00, 0.00, 0.00),
}


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the repository root containing `pyproject.toml` or `data/pulsestack`."""
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "pyproject.toml").exists() or (candidate / "data" / "pulsestack").exists():
            return candidate
    return current


@dataclass
class CourseConfig:
    """Resolved runtime configuration for LLM & embedding providers."""

    provider: str = "mock"
    embedding_provider: str = "local_hash"
    model_strong: str = "mock-strong"
    model_fast: str = "mock-fast"
    embedding_model: str = "local-hash"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434/v1"
    local_st_model: str = "BAAI/bge-small-en-v1.5"
    repo_root: Path = field(default_factory=find_repo_root)

    @property
    def data_dir(self) -> Path:
        return self.repo_root / "data"

    @property
    def corpus_dir(self) -> Path:
        return self.data_dir / "pulsestack"

    @property
    def eval_dir(self) -> Path:
        return self.data_dir / "eval"

    def model_for_tier(self, tier: str = "strong") -> str:
        return self.model_fast if tier == "fast" else self.model_strong


def estimate_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int = 0,
    cached_input_tokens: int = 0,
) -> float:
    """Estimate USD cost for a single LLM or embedding call."""
    in_price, cached_price, out_price = MODEL_PRICING_PER_1M.get(model, (1.00, 0.25, 4.00))
    billable_uncached = max(0, input_tokens - cached_input_tokens)
    cost = (
        (billable_uncached / 1_000_000) * in_price
        + (cached_input_tokens / 1_000_000) * cached_price
        + (output_tokens / 1_000_000) * out_price
    )
    return round(cost, 8)


def load_config(env_path: Path | None = None, force_provider: str | None = None) -> CourseConfig:
    """Load `.env` and auto-detect the user's configured BYOK provider."""
    repo_root = find_repo_root()
    dotenv_file = env_path or (repo_root / ".env")
    if _load_dotenv is not None and dotenv_file.exists():
        _load_dotenv(dotenv_file, override=False)

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").strip()
    local_st_model = os.getenv("LOCAL_ST_MODEL", "BAAI/bge-small-en-v1.5").strip()

    requested = (force_provider or os.getenv("RAGCOURSE_PROVIDER", "auto")).strip().lower()
    if requested == "auto":
        if openai_key:
            provider = "openai"
        elif anthropic_key:
            provider = "anthropic"
        elif gemini_key:
            provider = "gemini"
        else:
            provider = "mock"
    else:
        provider = requested

    if provider == "openai":
        strong = os.getenv("OPENAI_MODEL_STRONG", "gpt-4.1")
        fast = os.getenv("OPENAI_MODEL_FAST", "gpt-4.1-mini")
    elif provider == "anthropic":
        strong = os.getenv("ANTHROPIC_MODEL_STRONG", "claude-sonnet-4-5")
        fast = os.getenv("ANTHROPIC_MODEL_FAST", "claude-haiku-4-5")
    elif provider == "gemini":
        strong = os.getenv("GEMINI_MODEL_STRONG", "gemini-2.5-pro")
        fast = os.getenv("GEMINI_MODEL_FAST", "gemini-2.5-flash")
    elif provider == "ollama":
        strong = os.getenv("OLLAMA_MODEL_STRONG", "qwen2.5:14b")
        fast = os.getenv("OLLAMA_MODEL_FAST", "qwen2.5:7b")
    else:
        provider = "mock"
        strong = "mock-strong"
        fast = "mock-fast"

    req_emb = os.getenv("RAGCOURSE_EMBEDDING_PROVIDER", "auto").strip().lower()
    if req_emb == "auto":
        if openai_key:
            emb_provider = "openai"
            emb_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        elif gemini_key:
            emb_provider = "gemini"
            emb_model = os.getenv("GEMINI_EMBEDDING_MODEL", "text-embedding-004")
        else:
            emb_provider = "local_hash"
            emb_model = "local-hash"
    elif req_emb == "openai":
        emb_provider = "openai"
        emb_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    elif req_emb == "gemini":
        emb_provider = "gemini"
        emb_model = os.getenv("GEMINI_EMBEDDING_MODEL", "text-embedding-004")
    elif req_emb == "local_st":
        emb_provider = "local_st"
        emb_model = local_st_model
    else:
        emb_provider = "local_hash"
        emb_model = "local-hash"

    return CourseConfig(
        provider=provider,
        embedding_provider=emb_provider,
        model_strong=strong,
        model_fast=fast,
        embedding_model=emb_model,
        openai_api_key=openai_key,
        anthropic_api_key=anthropic_key,
        gemini_api_key=gemini_key,
        ollama_base_url=ollama_url,
        local_st_model=local_st_model,
        repo_root=repo_root,
    )
