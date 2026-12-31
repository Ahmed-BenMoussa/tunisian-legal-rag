"""SQLite store, the source of truth for search. Rebuilt from the JSONL files.

Run: legalrag index db
"""
from __future__ import annotations

import json
import logging
import sqlite3

from legalrag.config import (PROCESSED_DIR, data_file, language_settings, load_codes,
                             split_max_chars)
from legalrag.index.split import split_article, units
from legalrag.text.normalize import normalize

log = logging.getLogger(__name__)
DB_PATH = PROCESSED_DIR / "legalrag.db"

SCHEMA = """
CREATE TABLE documents(doc_id TEXT PRIMARY KEY, code_id TEXT, code_name TEXT,
  language TEXT, source_url TEXT, file_hash TEXT, version_date TEXT,
  is_authentic INTEGER, status TEXT);
CREATE TABLE articles(article_id TEXT PRIMARY KEY, doc_id TEXT REFERENCES documents,
  article_label TEXT, article_seq INTEGER, chapter_path TEXT, text_raw TEXT,
  page_start INTEGER, page_end INTEGER);
CREATE TABLE chunks(chunk_id TEXT PRIMARY KEY, article_id TEXT REFERENCES articles,
  part_index INTEGER, text_context TEXT, text_norm TEXT);
"""


def read_rows(code_id: str, kind: str) -> list[dict]:
    with data_file(code_id, kind).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def chunks_of(article: dict, code_name: str, options: dict, max_chars: int) -> list[tuple]:
    """(chunk_id, article_id, part_index, text_context, text_norm) rows."""
    text = article["text_raw"]
    parts = split_article(text, max_chars)
    opening = units(text)[0].strip() if len(parts) > 1 else ""
    # A very long opening would fill every part: repeat only its first line.
    if len(opening) > max_chars // 4:
        opening = opening.splitlines()[0]
    rows = []
    for index, part in enumerate(parts):
        context = [code_name, *article["chapter_path"]]
        if index:
            context.append(opening)
        context = "\n".join([*context, part.strip()])
        rows.append((f"{article['article_id']}#{index}", article["article_id"], index,
                     context, normalize(context, options)))
    return rows


def build_db() -> bool:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    partial = DB_PATH.with_suffix(".part")
    partial.unlink(missing_ok=True)
    max_chars, ok, report = split_max_chars(), True, ["# Index report", ""]
    connection = sqlite3.connect(partial)
    try:
        connection.executescript(SCHEMA)
        for code in load_codes():
            try:
                documents = read_rows(code["code_id"], "documents")
                articles = read_rows(code["code_id"], "articles")
            except FileNotFoundError as exc:
                log.error("%s: %s", code["code_id"], exc)
                ok = False
                continue
            names = {d["doc_id"]: d["code_name"] for d in documents}
            options = language_settings(code["language"])["normalize"]
            connection.executemany(
                "INSERT INTO documents VALUES (:doc_id, :code_id, :code_name, :language,"
                " :source_url, :file_hash, :version_date, :is_authentic, :status)", documents)
            total = 0
            for a in articles:
                connection.execute(
                    "INSERT INTO articles VALUES (?,?,?,?,?,?,?,?)",
                    (a["article_id"], a["doc_id"], a["article_label"], a["article_seq"],
                     json.dumps(a["chapter_path"], ensure_ascii=False), a["text_raw"],
                     a["page_start"], a["page_end"]))
                chunks = chunks_of(a, names[a["doc_id"]], options, max_chars)
                connection.executemany("INSERT INTO chunks VALUES (?,?,?,?,?)", chunks)
                total += len(chunks)
                if len(chunks) > 1 or len(a["text_raw"]) > max_chars:
                    sizes = [len(p) for p in split_article(a["text_raw"], max_chars)]
                    report.append(f"- `{a['article_id']}` (page {a['page_start']}): "
                                  f"{len(a['text_raw'])} characters -> parts of {sizes}")
            log.info("%s: %d articles, %d chunks", code["code_id"], len(articles), total)
        connection.commit()
    finally:
        connection.close()
    partial.replace(DB_PATH)
    (PROCESSED_DIR / "index_report.md").write_text("\n".join(report), encoding="utf-8")
    log.info("database: %s", DB_PATH)
    return ok
