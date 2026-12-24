"""SQLite access. Tables: documents, articles, xrefs. Source of truth for text + metadata."""

SCHEMA = '''
CREATE TABLE IF NOT EXISTS documents(
  doc_id INTEGER PRIMARY KEY, code_id TEXT, code_name TEXT, language TEXT,
  source_url TEXT, file_hash TEXT, version_date TEXT,
  is_authentic INTEGER, status TEXT DEFAULT 'current');
CREATE TABLE IF NOT EXISTS articles(
  article_id INTEGER PRIMARY KEY, doc_id INTEGER, article_label TEXT,
  article_seq INTEGER, chapter_path TEXT, text_raw TEXT, text_norm TEXT,
  part_index INTEGER DEFAULT 0, parent_id INTEGER);
CREATE TABLE IF NOT EXISTS xrefs(
  from_article_id INTEGER, to_article_label TEXT, resolved_article_id INTEGER);
'''
