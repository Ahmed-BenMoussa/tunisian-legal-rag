# Architecture
Offline ingestion: Acquire -> Extract -> Parse -> Validate -> Stores (metadata DB, BM25, vectors)
Online query: Analyze -> Retrieve (BM25 + vectors, RRF) -> Rerank + expand -> Answer -> Verify
Evaluation harness spans both.

Gates: each stage must pass a check (see validate.py) before the next runs.
