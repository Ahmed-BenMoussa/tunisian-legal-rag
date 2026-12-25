
"""Typer CLI: legalrag ingest|index|search|ask."""

import logging

import typer
app = typer.Typer(help="Tunisian legal RAG")

@app.command()
def ingest(stage: str = typer.Argument("all"), ocr_lang: str = ""):
    """Run ingestion stage: acquire|extract|parse|validate|all."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if stage == "acquire":
        from legalrag.ingest.acquire import acquire
        if not acquire():
            raise typer.Exit(code=1)
        return

    if stage == "extract":
        from legalrag.ingest.extract import extract
        if not extract(ocr_lang):
            raise typer.Exit(code=1)
        return
    
    raise NotImplementedError

@app.command()
def index(kind: str = "all"):
    """Build indexes: bm25|vectors|all."""
    raise NotImplementedError

@app.command()
def search(query: str, k: int = 5):
    """Retrieval only, no LLM. Prints code, article, score."""
    raise NotImplementedError

@app.command()
def ask(query: str):
    """Full pipeline with citations."""
    raise NotImplementedError

if __name__ == "__main__":
    app()