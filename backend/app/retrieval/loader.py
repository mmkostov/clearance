"""Shared Markdown knowledge loader and chunker."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocument(BaseModel):
    """Validated metadata and body of a synthetic knowledge document."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str
    title: str
    authorized_groups: list[str] = Field(..., min_length=1)
    version: str
    last_updated: str
    content: str
    source_path: str


class KnowledgeChunk(BaseModel):
    """Single retrievable chunk derived from a KnowledgeDocument."""

    doc_id: str
    chunk_id: str
    title: str
    authorized_groups: list[str]
    version: str
    last_updated: str
    content: str


def parse_markdown_document(path: Path) -> KnowledgeDocument:
    """Parse YAML frontmatter and body from a knowledge Markdown file."""
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---\n"):
        raise ValueError(f"Missing YAML frontmatter in {path}")
    parts = raw.split("\n---\n", maxsplit=1)
    if len(parts) != 2:
        raise ValueError(f"Unterminated YAML frontmatter in {path}")
    frontmatter_raw = parts[0][4:]
    body = parts[1].strip()
    metadata: dict[str, Any] = yaml.safe_load(frontmatter_raw) or {}
    return KnowledgeDocument(
        doc_id=str(metadata["doc_id"]),
        title=str(metadata["title"]),
        authorized_groups=[str(g).strip().lower() for g in metadata["authorized_groups"]],
        version=str(metadata["version"]),
        last_updated=str(metadata["last_updated"]),
        content=body,
        source_path=str(path),
    )


def load_all_documents(knowledge_dir: Path) -> list[KnowledgeDocument]:
    """Load and sort all Markdown documents under knowledge_dir."""
    docs: list[KnowledgeDocument] = []
    for path in sorted(knowledge_dir.rglob("*.md")):
        docs.append(parse_markdown_document(path))
    return docs


def chunk_document(
    doc: KnowledgeDocument,
    chunk_size: int = 600,
    chunk_overlap: int = 100,
) -> list[KnowledgeChunk]:
    """Split a document into overlapping paragraph-aware chunks with stable IDs."""
    paragraphs = [p.strip() for p in doc.content.split("\n\n") if p.strip()]
    chunks_text: list[str] = []
    current = ""

    for para in paragraphs:
        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= chunk_size or not current:
            current = candidate
        else:
            chunks_text.append(current)
            tail = current[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
            current = f"{tail}\n\n{para}".strip() if tail else para
            if len(current) > chunk_size * 1.5:
                chunks_text.append(para[:chunk_size])
                current = para[max(0, chunk_size - chunk_overlap) :]

    if current:
        chunks_text.append(current)

    result: list[KnowledgeChunk] = []
    for idx, text in enumerate(chunks_text, start=1):
        result.append(
            KnowledgeChunk(
                doc_id=doc.doc_id,
                chunk_id=f"{doc.doc_id}#chunk-{idx:02d}",
                title=doc.title,
                authorized_groups=list(doc.authorized_groups),
                version=doc.version,
                last_updated=doc.last_updated,
                content=text,
            )
        )
    return result
