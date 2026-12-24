"""Typer CLI: legalrag ingest|index|search|ask."""

import typer
app = typer.Typer(help="Tunisian legal RAG")

@app.command()
def ingest(stage: str = "all"):
    """Run ingestion stage: acquire|extract|parse|validate|all."""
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
