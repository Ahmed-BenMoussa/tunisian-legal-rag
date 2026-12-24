"""Pydantic models shared across stages (Document, Article, Chunk, Hit, Answer)."""

from pydantic import BaseModel

class Article(BaseModel):
    article_id: int
    doc_id: int
    article_label: str          # display form, e.g. "12 bis"
    article_seq: int            # integer ordering for neighbour lookup
    chapter_path: str = ""
    text_raw: str
    text_norm: str
    part_index: int = 0
    parent_id: int | None = None

class Hit(BaseModel):
    article_id: int
    score: float
    source: str                 # bm25 | vector | rerank
