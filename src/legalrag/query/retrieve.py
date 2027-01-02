"""Keyword retrieval: each article once, ranked by its best chunk."""
import sqlite3

from legalrag.config import language_settings
from legalrag.text.normalize import keywords


def search(connection: sqlite3.Connection, query: str, k: int = 5,
           language: str = "") -> list[dict]:
    words = keywords(query, language_settings(language)["normalize"])
    if not words:
        return []
    match = " OR ".join(f'"{w}"' for w in dict.fromkeys(words))
    rows = connection.execute(
        "SELECT b.article_id, -bm25(bm25), d.code_name, a.article_label, a.page_start, "
        "a.text_raw FROM bm25 b JOIN articles a USING (article_id) "
        "JOIN documents d USING (doc_id) "
        "WHERE bm25 MATCH ? AND d.status = 'current' ORDER BY bm25(bm25)", (match,))
    results: dict[str, dict] = {}
    for article_id, score, code_name, label, page, text in rows:
        results.setdefault(article_id, {
            "article_id": article_id, "score": score, "code_name": code_name,
            "article_label": label, "page": page, "text_raw": text})
        if len(results) == k:
            break
    return list(results.values())
