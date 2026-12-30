"""Records shared by the pipeline stages (see the data model in docs/architecture.md)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Document:
    """One legal text. A PDF with annexed laws gives several documents."""
    doc_id: str
    code_id: str
    code_name: str
    language: str
    source_url: str
    file_hash: str
    version_date: str
    is_authentic: bool
    status: str = "current"


@dataclass
class Article:
    article_id: str
    doc_id: str
    article_label: str
    article_seq: int
    chapter_path: list[str] = field(default_factory=list)
    text_raw: str = ""
    page_start: int = 0
    page_end: int = 0
    text_context: str = ""         # code name, parent headings, then text_raw: to embed
    text_norm: str = ""            # filled when indexing
    part_index: int = 0            # for long articles split into parts
    parent_id: str | None = None
