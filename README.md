# Tunisian legal RAG

Question answering over Tunisian legal codes, with article-level citations.
Learning project. Not legal advice.

## Pipeline
Offline: acquire -> extract -> parse -> validate -> index
Online:  analyze -> retrieve -> rerank -> answer -> verify
Evaluation harness in `eval/` measures both.

## Quick start
```
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
legalrag --help
```
See `docs/architecture.md` and `docs/decisions.md`.
