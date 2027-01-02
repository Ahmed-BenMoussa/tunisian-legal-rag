# Decisions

Recorded 2026-12-25. Add a new row when a choice changes; do not erase history.

## Project

| Decision | Why | Consequence |
|---|---|---|
| Plain Python, no orchestration framework | Easier to understand and debug | We write the glue code |
| Start with 3 codes | Evaluate retrieval before scaling | Other texts are "not found" |
| Arabic only for now | Arabic is the authentic version | French is out of the corpus |
| Typer command line, no reliance on the Makefile | `make` is usually absent on Windows | Run stages with `legalrag` |

## Ingestion

| Decision | Why | Consequence |
|---|---|---|
| PDFs can be added by hand; `acquire` registers them | The source site returned HTTP 403 to the script | Keep `source_url` in `codes.yaml` |
| `cut_pdf.py` may overwrite a PDF in `data/raw` | Remove blank and irrelevant pages before OCR | The original stays in `data/original/`; this replaces the "never modify" rule |
| Cut French pages out of the PDF | Keep Arabic only | Record each command below |
| OCR by default (Tesseract, `config/languages.yaml`) | The Personal Status Code text layer gave no Arabic letters | Slower; errors need review |
| Render at 200 dpi | At 300 dpi, whole lines were dropped | Recheck on each new PDF |
| Remove the watermark in memory before OCR | It crosses the article text | The PDF on disk is unchanged |
| Keep the other extractors | Comparison | Not used by `parse` |
| Parse the main code and annexed laws by section | Annex numbering restarts at 1 | Article labels are unique only within a section |
| Keep amendment notes in `text_raw` | Part of the published text | They will be indexed |
| Fix OCR errors only through `config/corrections.csv` | No silent fixes | Check against the page image |
| Parsing markers and OCR language in `config/languages.yaml` | One source per language | `parse_rules.yaml` and `ocr.yaml` removed |
| Ids: `code:language:section` and `...:label` | Needed before the database | A repeated label gets `~2`; ids can change when parsing changes |

| Two groups: heading keywords (`headings.yaml`) and article markers (`languages.yaml`); no fixed levels | Heading order differs between codes | A new heading replaces its own kind and keeps the parents (`keep_parents`); check the heading tree |
| One chunk per article; `text_context` adds code name and headings | Context for search, exact text for quoting | Embed `text_context`, cite `text_raw` |

| Parts of long articles go in a `chunks` table, not `parent_id` rows | Articles stay whole for quoting | A search hit on any chunk returns its article |
| Split above 1500 characters, at items or sentence ends | Embedding models truncate long input | Revisit with the chosen model's token limit |

## Cut commands
None recorded yet.

## Open
- Embedding model and reranker (benchmark on the evaluation set).
- Vector store: Qdrant, LanceDB or Chroma.
- (Decided) Keyword index: SQLite FTS5, with our own light Arabic stemming.
- Generation backend: Ollama or API.
- Checking the automatic document titles of annexed laws.

## Known limits
- Tesseract confidence is not measured accuracy.
- Headings without a keyword may end up inside the previous article.
- Only the Personal Status Code PDF has been checked against its pages.
