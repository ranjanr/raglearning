"""Chunking strategies for software support docs: fixed, structure-aware, parent-child, contextual."""

from __future__ import annotations

import re

from ragcourse.corpus import Chunk, SupportDocument
from ragcourse.llm import LLMClient


def chunk_fixed_size(
    docs: list[SupportDocument],
    chunk_chars: int = 500,
    overlap_chars: int = 80,
) -> list[Chunk]:
    """Naive fixed-character sliding window chunker (intentionally breaks code blocks & tables!)."""
    chunks: list[Chunk] = []
    step = max(1, chunk_chars - overlap_chars)
    for doc in docs:
        text = doc.content
        for idx, start in enumerate(range(0, len(text), step)):
            piece = text[start : start + chunk_chars].strip()
            if not piece:
                continue
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}#fixed-{idx}",
                    doc_id=doc.doc_id,
                    text=piece,
                    metadata=doc.to_metadata(),
                )
            )
            if start + chunk_chars >= len(text):
                break
    return chunks


def _split_markdown_blocks(text: str) -> list[str]:
    """Split markdown into atomic blocks while NEVER splitting inside fenced code blocks or tables."""
    lines = text.splitlines()
    blocks: list[str] = []
    buf: list[str] = []
    in_fence = False

    def flush() -> None:
        if buf:
            joined = "\n".join(buf).strip()
            if joined:
                blocks.append(joined)
            buf.clear()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_fence:
                buf.append(line)
                in_fence = False
                flush()
            else:
                flush()
                in_fence = True
                buf.append(line)
            continue

        if in_fence:
            buf.append(line)
            continue

        # New Markdown heading starts a new semantic section
        if re.match(r"^#{1,4}\s+", stripped):
            flush()
            buf.append(line)
            continue

        # Blank line separates paragraphs unless inside a markdown table
        if not stripped:
            flush()
            continue

        buf.append(line)

    flush()
    return blocks


def chunk_structure_aware(
    docs: list[SupportDocument],
    max_chars: int = 900,
) -> list[Chunk]:
    """Structure-aware chunker preserving Markdown headings, code blocks, stack traces, and tables."""
    chunks: list[Chunk] = []
    for doc in docs:
        blocks = _split_markdown_blocks(doc.content)
        current_heading = doc.title
        grouped: list[str] = []
        current_len = 0
        chunk_idx = 0

        def emit() -> None:
            nonlocal chunk_idx, current_len
            if not grouped:
                return
            body = "\n\n".join(grouped).strip()
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}#sec-{chunk_idx}",
                    doc_id=doc.doc_id,
                    text=body,
                    metadata={**doc.to_metadata(), "section_heading": current_heading},
                )
            )
            chunk_idx += 1
            grouped.clear()
            current_len = 0

        for block in blocks:
            if block.startswith("#"):
                if grouped:
                    emit()
                current_heading = block.lstrip("# ").strip()
                grouped.append(block)
                current_len = len(block)
                continue

            if current_len + len(block) + 2 > max_chars and grouped:
                emit()
                grouped.append(f"## {current_heading}")
                current_len = len(grouped[0])

            grouped.append(block)
            current_len += len(block) + 2

        emit()
    return chunks


def chunk_parent_child(
    docs: list[SupportDocument],
    child_chars: int = 420,
) -> list[Chunk]:
    """Hierarchical parent-child chunker: retrieve small precise children, return full parent doc."""
    chunks: list[Chunk] = []
    for doc in docs:
        children = chunk_structure_aware([doc], max_chars=child_chars)
        for idx, ch in enumerate(children):
            ch.chunk_id = f"{doc.doc_id}#child-{idx}"
            ch.parent_text = doc.content
            chunks.append(ch)
    return chunks


def add_contextual_prefixes(
    chunks: list[Chunk],
    docs_by_id: dict[str, SupportDocument],
    llm: LLMClient | None = None,
    use_llm: bool = False,
) -> list[Chunk]:
    """Anthropic-style Contextual Retrieval: prepend situating document context to each chunk.

    When `use_llm=False` (fast & free default), uses deterministic structured metadata framing.
    When `use_llm=True`, calls `llm` (tier='fast') to synthesize a concise situating prefix.
    """
    enriched: list[Chunk] = []
    for ch in chunks:
        doc = docs_by_id.get(ch.doc_id)
        if doc is None:
            enriched.append(ch)
            continue

        if use_llm and llm is not None:
            prompt = (
                f"<document>\nTitle: {doc.title}\nVersion: {doc.product_version}\n"
                f"Component: {doc.component}\nRegion: {doc.region}\n"
                f"{doc.content[:1500]}\n</document>\n\n"
                f"<chunk>\n{ch.text}\n</chunk>\n\n"
                "Write a 1-2 sentence succinct context situating this chunk within the document "
                "for search retrieval (include version, component, error codes, and deprecation status if any)."
            )
            prefix = llm.complete(prompt, tier="fast", max_tokens=100, label="contextual_prefix").text.strip()
        else:
            status = (
                f"DEPRECATED in {doc.deprecated_in} (superseded by {doc.superseded_by})"
                if doc.deprecated_in
                else f"Active ({doc.product_version})"
            )
            codes = f" | Error codes: {', '.join(doc.error_codes)}" if doc.error_codes else ""
            prefix = (
                f"[Context: {doc.doc_id} | {doc.title} | Type: {doc.doc_type} | "
                f"Component: {doc.component} | Region: {doc.region} | Status: {status}{codes}]"
            )

        enriched.append(
            Chunk(
                chunk_id=ch.chunk_id,
                doc_id=ch.doc_id,
                text=ch.text,
                metadata=dict(ch.metadata),
                contextual_prefix=prefix,
                parent_text=ch.parent_text,
            )
        )
    return enriched
