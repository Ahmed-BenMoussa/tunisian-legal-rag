"""Typer CLI: legalrag ingest|index|search|ask|test."""

import logging
import subprocess
import sys

import typer

from legalrag.config import ROOT

app = typer.Typer(help="Tunisian legal RAG")


@app.command()
def ingest(stage: str = typer.Argument("all"), ocr_lang: str = ""):
    """Run ingestion stage: acquire|extract|parse|validate (all: not yet)."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # Imports are local so that each stage only needs its own dependencies.
    if stage == "acquire":
        from legalrag.ingest.acquire import acquire
        ok = acquire()
    elif stage == "extract":
        from legalrag.ingest.extract import extract
        ok = extract(ocr_lang)
    elif stage == "parse":
        from legalrag.ingest.parse import parse
        ok = parse()
    elif stage == "validate":
        from legalrag.ingest.validate import validate
        ok = validate()
    else:
        raise NotImplementedError
    if not ok:
        raise typer.Exit(code=1)


@app.command()
def index(kind: str = typer.Argument("all")):
    """Build: db (bm25, vectors and all: not yet)."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if kind != "db":
        raise NotImplementedError
    from legalrag.db import build_db
    if not build_db():
        raise typer.Exit(code=1)


@app.command()
def search(query: str, k: int = 5):
    """Retrieval only, no LLM. Prints code, article, score."""
    raise NotImplementedError


@app.command()
def ask(query: str):
    """Full pipeline with citations."""
    raise NotImplementedError


@app.command()
def test(name: str = typer.Argument("all", help="all, or X for tests/test_X.py")):
    """Run all tests, or one test file: legalrag test parse."""
    target = ROOT / "tests" if name == "all" else ROOT / "tests" / f"test_{name}.py"
    if not target.exists():
        available = sorted(p.stem.removeprefix("test_") for p in (ROOT / "tests").glob("test_*.py"))
        raise typer.BadParameter(f"no tests named '{name}'. Available: all, {', '.join(available)}")
    result = subprocess.run([sys.executable, "-m", "pytest", str(target)], cwd=ROOT)
    raise typer.Exit(code=result.returncode)


if __name__ == "__main__":
    app()
