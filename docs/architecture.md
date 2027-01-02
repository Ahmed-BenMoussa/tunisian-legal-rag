# Architecture

A retrieval-augmented system that answers questions about selected Tunisian legal
texts and cites the code and article. A learning project, not legal advice.

## Overview
Two pipelines that share only the stores.

    Offline: acquire -> (trim) -> extract -> parse -> validate -> index
    Online:  analyze -> retrieve -> rerank and expand -> answer -> verify

## Ingestion

| Stage | Input | Output | Status |
|---|---|---|---|
| acquire | `config/codes.yaml`, `data/raw/` | `data/raw/manifest.csv` | implemented |
| cut (optional, `scripts/cut_pdf.py`) | a PDF, original saved in `data/original/` | the same file in `data/raw/`, new hash in the manifest | implemented |
| extract | manifest, `config/languages.yaml` | `data/interim/extraction_test/` | implemented |
| parse | OCR pages, `config/languages.yaml`, `config/corrections.csv` (optional) | `data/processed/` | implemented |
| validate | `data/reviewed/`, else `data/processed/` | `data/processed/quality_report.md` | implemented |

- **acquire** downloads or registers each PDF and records its hash and size.
- **extract** saves per-page text from PyMuPDF, pdfplumber, qalam and Tesseract,
  with a comparison in `report.md`. Only the OCR text goes further.
- **parse** writes articles, footnotes and unassigned text as JSONL, plus
  `parse_report.md`.
- **validate** checks gaps, duplicates, lengths and cross-references.
  It never fixes data silently.

## Parsed records
Defined in `src/legalrag/schemas.py`. `parse` writes one `Document` per section and
one `Article` per article. `text_context` (code name, parent headings, article) is
for embedding; `text_raw` is what gets quoted. Headings are configured per code in
`config/headings.yaml`. `text_norm` stays empty until indexing.

## Stores
- BM25 (SQLite FTS5, implemented): normalized, lightly stemmed chunks.
- SQLite (`data/processed/legalrag.db`, implemented): tables `documents`, `articles`
  and `chunks`. Long articles have several chunks that share one `article_id`.
- Vector index with multilingual embeddings.
- Both indexes store only `article_id`.

Target tables:

    documents(doc_id, code_id, code_name, language, source_url, file_hash,
              version_date, is_authentic, status)
    articles(article_id, doc_id, article_label, article_seq, chapter_path,
             text_raw, text_norm, part_index, parent_id)
    xrefs(from_article_id, to_article_label, resolved_article_id)

## Online query (planned)
1. Analyze: detect language, normalize like the documents, filter `status = current`.
2. Retrieve: BM25 and vector search (about 30 each), reciprocal rank fusion.
3. Rerank and expand: keep about 5, add neighbours and cross-references.
4. Answer: only from supplied articles, cite every claim, otherwise "not found",
   with a disclaimer.
5. Verify in code: cited ids are in the context; abstain below a score threshold.

## Evaluation
`python eval/run_eval.py` (implemented) scores `eval/questions.csv` with recall@1/3/5
and MRR, by code and category, and logs traces in `eval/reports/`. Citation and
abstention accuracy are planned.

## Command line
`legalrag ingest acquire|extract|parse|validate`. Other commands are not implemented.
