"""Typer CLI: legalrag ingest|index|search|ask|test."""

import logging
import sqlite3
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
    """Build: db | bm25 | all (db then bm25). Vectors: not yet."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if kind not in ("db", "bm25", "all"):
        raise NotImplementedError
    from legalrag.db import build_db
    from legalrag.index.build_bm25 import build_bm25
    steps = {"db": [build_db], "bm25": [build_bm25], "all": [build_db, build_bm25]}[kind]
    if not all([step() for step in steps]):
        raise typer.Exit(code=1)


@app.command()
def search(query: str, k: int = typer.Option(5, "--k", "-k", help="number of results")):
    """Retrieval only, no LLM. Prints code, article, score."""
    from legalrag.db import DB_PATH
    from legalrag.query.retrieve import search as find
    if not DB_PATH.exists():
        typer.echo("no database: run `legalrag index` first")
        raise typer.Exit(code=1)
    connection = sqlite3.connect(DB_PATH)
    try:
        results = find(connection, query, k)
    finally:
        connection.close()
    if not results:
        typer.echo("not found in the corpus")
    for r in results:
        typer.echo(f"{r['score']:6.2f}  {r['code_name'][:40]} | {r['article_label']} "
                   f"(page {r['page']})  [{r['article_id']}]")
        typer.echo("        " + " ".join(r["text_raw"].split())[:150])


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
