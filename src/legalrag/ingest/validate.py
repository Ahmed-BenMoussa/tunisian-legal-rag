"""Stage 4 of ingestion: check the parsed (or reviewed) articles. Changes nothing.

Run: legalrag ingest validate
"""
from __future__ import annotations

import json
import logging
import re
import sys

from legalrag.config import CONFIG_DIR, PROCESSED_DIR, ROOT, language_settings, load_codes, load_yaml
from legalrag.ingest.xrefs import find_references

log = logging.getLogger(__name__)
REVIEWED_DIR = ROOT / "data" / "reviewed"
DEFAULTS = {"min_chars": 25, "max_chars": 1500, "max_heading_chars": 150}


def thresholds() -> dict:
    for name in ("thresholds.yaml", "threshold.yaml"):
        if (CONFIG_DIR / name).exists():
            return {**DEFAULTS, **(load_yaml(name).get("validate") or {})}
    return DEFAULTS


def number_of(label: str) -> int | None:
    word = (label.split() or [""])[0]
    if word in ("الأول", "وحيد"):
        return 1
    return int(word) if word.isdigit() else None


def check_articles(articles: list[dict], settings: dict, limits: dict) -> tuple[list, list]:
    """Return (errors, warnings) as readable lines."""
    errors, warnings, ids, numbers, previous = [], [], set(), {}, {}
    markers = settings["article_markers"]
    inner = re.compile(rf"\n\W{{0,3}}(?:{'|'.join(map(re.escape, markers))})\s+\d+\s*[.\-(]")
    for a in articles:
        numbers.setdefault(a["doc_id"], set()).add(number_of(a["article_label"]))
    for a in articles:
        where = f"`{a['article_id']}` (page {a['page_start']})"
        text, doc = a["text_raw"].strip(), a["doc_id"]
        if a["article_id"] in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(a["article_id"])
        if not text:
            errors.append(f"{where}: empty text")
        if a.get("text_context") and not a["text_context"].endswith(a["text_raw"]):
            errors.append(f"{where}: text_context does not match text_raw")

        number = number_of(a["article_label"])
        if number is None:
            errors.append(f"{where}: unreadable label `{a['article_label']}`")
        else:
            last = previous.get(doc)
            if last is None and number != 1:
                warnings.append(f"{where}: document starts at {number}")
            elif last is not None and number == last and " " not in a["article_label"]:
                errors.append(f"{where}: number {number} appears twice")
            elif last is not None and number < last:
                warnings.append(f"{where}: {number} comes after {last}")
            elif last is not None and number > last + 1:
                missing = f"{last + 1}" if number == last + 2 else f"{last + 1}-{number - 1}"
                warnings.append(f"{where}: missing {missing} before {number}")
            previous[doc] = number

        if 0 < len(text) < limits["min_chars"]:
            warnings.append(f"{where}: very short ({len(text)} characters)")
        if len(text) > limits["max_chars"]:
            warnings.append(f"{where}: very long ({len(text)} characters)")
        if inner.search(text):
            warnings.append(f"{where}: another article seems to start inside it")
        if any(len(h) > limits["max_heading_chars"] for h in a["chapter_path"]):
            warnings.append(f"{where}: very long parent heading")
        if re.search("[\ufffd|_{}<>]", text):
            warnings.append(f"{where}: unusual characters (OCR noise?)")
        for target in find_references(text, markers):
            if int(target) not in numbers[doc]:
                warnings.append(f"{where}: refers to article {target}, not found here")
    return errors, warnings


def validate() -> bool:
    """Write quality_report.md. Returns False if there are errors or missing files."""
    report, ok = ["# Quality report", ""], True
    for code in load_codes():
        name = f"{code['code_id']}.articles.jsonl"
        path = REVIEWED_DIR / name
        if not path.exists():
            path = PROCESSED_DIR / name
        if not path.exists():
            log.error("%s: no articles, run `legalrag ingest parse`", code["code_id"])
            ok = False
            continue
        with path.open(encoding="utf-8") as handle:
            articles = [json.loads(line) for line in handle if line.strip()]
        errors, warnings = check_articles(
            articles, language_settings(code["language"]), thresholds())
        ok = ok and not errors and bool(articles)
        report += [f"## {code['code_id']}", "",
                   f"Source: `{path.relative_to(ROOT)}`. Articles: {len(articles)}. "
                   f"Errors: {len(errors)}. Warnings: {len(warnings)}.", "",
                   "### Errors", "", *[f"- {e}" for e in errors], "",
                   "### Warnings", "", *[f"- {w}" for w in warnings], ""]
        log.info("%s (%s): %d errors, %d warnings", code["code_id"], path.parent.name,
                 len(errors), len(warnings))
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    (PROCESSED_DIR / "quality_report.md").write_text("\n".join(report), encoding="utf-8")
    log.info("report: %s", PROCESSED_DIR / "quality_report.md")
    return ok


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if validate() else 1)
