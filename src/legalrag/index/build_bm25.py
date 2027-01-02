"""Build the BM25 keyword index (SQLite FTS5) from the chunks table.

Run: legalrag index bm25
"""
import logging
import sqlite3

from legalrag.config import language_settings
from legalrag.db import DB_PATH
from legalrag.text.normalize import keywords

log = logging.getLogger(__name__)


def fill_index(connection: sqlite3.Connection) -> int:
    connection.execute("DROP TABLE IF EXISTS bm25")
    connection.execute("CREATE VIRTUAL TABLE bm25 USING fts5(words, article_id UNINDEXED)")
    rows = connection.execute(
        "SELECT c.text_context, c.article_id, d.language FROM chunks c "
        "JOIN articles a USING (article_id) JOIN documents d USING (doc_id)").fetchall()
    for text, article_id, language in rows:
        options = language_settings(language)["normalize"]
        connection.execute("INSERT INTO bm25 VALUES (?, ?)",
                           (" ".join(keywords(text, options)), article_id))
    return len(rows)


def build_bm25() -> bool:
    if not DB_PATH.exists():
        log.error("no database: run `legalrag index db` first")
        return False
    connection = sqlite3.connect(DB_PATH)
    try:
        with connection:
            log.info("BM25: %d chunks indexed", fill_index(connection))
    finally:
        connection.close()
    return True
