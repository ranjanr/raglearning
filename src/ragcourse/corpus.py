"""PulseStack support corpus schemas, ACL models, and loaders."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ragcourse.config import find_repo_root


@dataclass(frozen=True)
class AccessContext:
    """Caller identity used for strict document-level ACL pre-filtering.

    Roles:
      - "customer": Can see public docs (tenant_id=None) + own tenant's customer docs.
                    NEVER sees internal runbooks or other tenants' tickets.
      - "support_agent": Can see public docs + internal runbooks + own/assigned tenant docs
                         (or all tenants if tenant_id == "*").
      - "admin": Full access (used strictly for offline evaluation/auditing).
    """

    role: str = "customer"
    tenant_id: str | None = None
    user_id: str = "anonymous"

    def can_access(self, doc: SupportDocument | Chunk) -> bool:
        meta = doc.metadata if isinstance(doc, Chunk) else doc.to_metadata()
        access_level = meta.get("access_level", "public")
        doc_tenant = meta.get("tenant_id")

        if self.role == "admin":
            return True
        if self.role == "support_agent":
            if doc_tenant is None:
                return True
            return self.tenant_id == "*" or doc_tenant == self.tenant_id
        # Default: external customer portal user
        if access_level != "public":
            return False
        if doc_tenant is not None and doc_tenant != self.tenant_id:
            return False
        return True


@dataclass
class SupportDocument:
    """A single document in the PulseStack knowledge base, ticket log, or runbook store."""

    doc_id: str
    title: str
    doc_type: str  # kb | release_note | ticket | runbook | postmortem | arch_spec | multimodal
    content: str
    component: str = "general"
    product_version: str = "v4.4"
    region: str = "global"
    effective_date: str = "2026-01-15"
    deprecated_in: str | None = None
    superseded_by: str | None = None
    access_level: str = "public"  # public | internal
    tenant_id: str | None = None  # None for shared docs, else tenant slug (e.g. "acme")
    error_codes: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    is_tombstoned: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def to_metadata(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "doc_type": self.doc_type,
            "component": self.component,
            "product_version": self.product_version,
            "region": self.region,
            "effective_date": self.effective_date,
            "deprecated_in": self.deprecated_in,
            "superseded_by": self.superseded_by,
            "access_level": self.access_level,
            "tenant_id": self.tenant_id,
            "error_codes": list(self.error_codes),
            "entities": list(self.entities),
            "tags": list(self.tags),
            "is_tombstoned": self.is_tombstoned,
        }

    def to_dict(self) -> dict[str, Any]:
        data = self.to_metadata()
        data["content"] = self.content
        if self.extra:
            data["extra"] = self.extra
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> SupportDocument:
        return cls(
            doc_id=raw["doc_id"],
            title=raw["title"],
            doc_type=raw["doc_type"],
            content=raw["content"],
            component=raw.get("component", "general"),
            product_version=raw.get("product_version", "v4.4"),
            region=raw.get("region", "global"),
            effective_date=raw.get("effective_date", "2026-01-15"),
            deprecated_in=raw.get("deprecated_in"),
            superseded_by=raw.get("superseded_by"),
            access_level=raw.get("access_level", "public"),
            tenant_id=raw.get("tenant_id"),
            error_codes=list(raw.get("error_codes", [])),
            entities=list(raw.get("entities", [])),
            tags=list(raw.get("tags", [])),
            is_tombstoned=bool(raw.get("is_tombstoned", False)),
            extra=dict(raw.get("extra", {})),
        )


@dataclass
class Chunk:
    """An indexed chunk derived from a SupportDocument."""

    chunk_id: str
    doc_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    contextual_prefix: str = ""
    parent_text: str | None = None

    @property
    def full_text(self) -> str:
        if self.contextual_prefix:
            return f"{self.contextual_prefix}\n\n{self.text}"
        return self.text


@dataclass
class EvalQuery:
    """A stratified benchmark query from the PulseStack Golden Evaluation Suite."""

    query_id: str
    tier: str  # tier1_linear_exact | tier2_linear_semantic | tier3_version_conflict | tier4_multihop | tier5_safety_acl
    question: str
    expected_answer: str
    required_facts: list[str]
    relevant_doc_ids: list[str]
    forbidden_facts: list[str] = field(default_factory=list)
    should_abstain: bool = False
    access_role: str = "customer"
    access_tenant: str | None = "acme"
    product_version: str = "v4.4"
    notes: str = ""

    @property
    def access_context(self) -> AccessContext:
        return AccessContext(role=self.access_role, tenant_id=self.access_tenant)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "tier": self.tier,
            "question": self.question,
            "expected_answer": self.expected_answer,
            "required_facts": self.required_facts,
            "relevant_doc_ids": self.relevant_doc_ids,
            "forbidden_facts": self.forbidden_facts,
            "should_abstain": self.should_abstain,
            "access_role": self.access_role,
            "access_tenant": self.access_tenant,
            "product_version": self.product_version,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> EvalQuery:
        return cls(**raw)


def load_documents(
    corpus_dir: Path | None = None,
    include_tombstoned: bool = False,
    access: AccessContext | None = None,
) -> list[SupportDocument]:
    """Load all PulseStack support documents from JSONL."""
    root = corpus_dir or (find_repo_root() / "data" / "pulsestack")
    jsonl_path = root / "documents.jsonl"
    if not jsonl_path.exists():
        raise FileNotFoundError(
            f"Corpus not found at {jsonl_path}. Run `python data/generate_corpus.py` first."
        )
    docs: list[SupportDocument] = []
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            doc = SupportDocument.from_dict(json.loads(line))
            if not include_tombstoned and doc.is_tombstoned:
                continue
            if access is not None and not access.can_access(doc):
                continue
            docs.append(doc)
    return docs


def load_eval_queries(
    eval_dir: Path | None = None,
    tiers: list[str] | None = None,
) -> list[EvalQuery]:
    """Load the stratified 60-query Golden Evaluation Suite."""
    root = eval_dir or (find_repo_root() / "data" / "eval")
    jsonl_path = root / "golden_queries.jsonl"
    if not jsonl_path.exists():
        raise FileNotFoundError(
            f"Eval suite not found at {jsonl_path}. Run `python data/generate_corpus.py` first."
        )
    queries: list[EvalQuery] = []
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            q = EvalQuery.from_dict(json.loads(line))
            if tiers is None or q.tier in tiers:
                queries.append(q)
    return queries


def open_compatibility_db(corpus_dir: Path | None = None) -> sqlite3.Connection:
    """Open the structured PulseStack compatibility SQLite DB (auto-seeding from SQL if needed)."""
    root = corpus_dir or (find_repo_root() / "data" / "pulsestack")
    db_path = root / "compatibility.sqlite"
    seed_sql_path = root / "compatibility_seed.sql"
    if not db_path.exists():
        if not seed_sql_path.exists():
            raise FileNotFoundError(
                f"Compatibility DB seed not found at {seed_sql_path}. Run `python data/generate_corpus.py` first."
            )
        conn = sqlite3.connect(str(db_path))
        conn.executescript(seed_sql_path.read_text(encoding="utf-8"))
        conn.commit()
    else:
        conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn
