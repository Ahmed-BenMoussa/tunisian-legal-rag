"""Stage 2 of ingestion (feasibility pass): extract per-page text with three libraries.

Nothing is cleaned or fixed here. The output is meant to be read by eye.
Run: python -m legalrag.ingest.extract [ocr_lang]
"""
from __future__ import annotations

import csv
import logging
import sys
import time
from pathlib import Path

import pdfplumber
import pymupdf

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
MIN_TEXT_CHARS = 50   # fewer non-space characters: treat the page as having no text layer
SAMPLE_LINES = 20
OCR_DPI = 300
LOW_CONFIDENCE = 75  # Tesseract word confidence (0-100) below which a page needs review
WATERMARK = b"Imprimerie"  # text identifying the stamp drawn across each page


def pymupdf_pages(path: Path) -> list[str]:
    with pymupdf.open(path) as doc:
        return [page.get_text("text", sort=True) for page in doc]


def pdfplumber_pages(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


def qalam_pages(path: Path) -> list[str]:
    import qalam

    return [page.text for page in qalam.Document(str(path))]


def remove_watermark(doc, page) -> None:
    """Skip the watermark object in the in-memory copy. The PDF on disk is untouched."""
    for xref, name, *_ in page.get_xobjects():
        if WATERMARK not in doc.xref_stream(xref):
            continue
        for content in page.get_contents():
            stream = doc.xref_stream(content)
            doc.update_stream(content, stream.replace(b"/" + name.encode() + b" Do", b""))


def ocr_pages(path: Path, lang: str) -> tuple[list[str], dict[int, float]]:
    """OCR every page with Tesseract: a text layer can exist and still be garbage."""
    import pytesseract
    from PIL import Image

    results, confidence = [], {}
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, 1):
            remove_watermark(doc, page)
            pix = page.get_pixmap(dpi=OCR_DPI, colorspace=pymupdf.csGRAY)
            image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            text, table = pytesseract.run_and_get_multiple_output(
                image, extensions=["txt", "tsv"], lang=lang)
            results.append(text)
            words = [line.split("\t") for line in table.splitlines()[1:]]
            scores = [float(w[10]) for w in words if len(w) == 12 and w[11].strip()]
            if scores:  # blank pages have no score
                confidence[number] = sum(scores) / len(scores)
            if number % 10 == 0 or number == len(doc):
                log.info("%s: OCR %d/%d", path.name, number, len(doc))
    return results, confidence


EXTRACTORS = {"pymupdf": pymupdf_pages, "pdfplumber": pdfplumber_pages,
              "qalam": qalam_pages}


def stats(pages: list[str]) -> dict:
    text = "".join(pages)
    return {
        "chars": sum(not c.isspace() for c in text),
        "letters": sum(c.isalpha() for c in text),
        "arabic": sum("\u0600" <= c <= "\u06ff" for c in text),
        # Presentation forms usually mean letter shapes were extracted, not letters.
        "shaped_forms": sum("\ufb50" <= c <= "\ufdff" or "\ufe70" <= c <= "\ufefc" for c in text),
        "unreadable": text.count("\ufffd") + sum("\ue000" <= c <= "\uf8ff" for c in text),
    }


def write_pages(folder: Path, pages: dict[int, str]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for number, text in pages.items():
        (folder / f"page_{number:04d}.txt").write_text(text, encoding="utf-8")


def middle_sample(pages: list[str]) -> str:
    lines = [line for line in "\n".join(pages).splitlines() if line.strip()]
    start = max(0, len(lines) // 2 - SAMPLE_LINES // 2)
    return "\n".join(lines[start:start + SAMPLE_LINES])


def verdict(result: dict, lang: str) -> str:
    """Automatic screening only: it cannot detect wrong words or wrong word order."""
    if not result["chars"]:
        return "empty"
    if result["unreadable"] > 0.05 * result["chars"]:
        return "unusable: undecodable glyphs"
    if result["shaped_forms"] > 0.05 * result["chars"]:
        return "unusable: letter shapes instead of letters"
    if lang != "ara":
        return "not judged"
    if result["arabic"] < 0.5 * result["letters"]:
        return "unusable: not Arabic"
    return "candidate: check by eye"


def analyse(results: dict[str, dict], lang: str) -> list[str]:
    if lang != "ara":
        return ["- No automatic verdict: run with `--ocr-lang ara` for Arabic documents."]
    good = [n for n, r in results.items() if verdict(r, lang).startswith("candidate")]
    layer = [n for n in good if n != "ocr"]
    if layer:
        return [f"- Text-layer candidates: {', '.join(layer)}.",
                "- Prefer one of them to OCR if reading order and words are right."]
    if "ocr" in good:
        return ["- No text-layer extractor returned usable Arabic.",
                "- Likely cause: the PDF fonts map glyphs to the wrong characters.",
                "- Recommendation: use the OCR output, and review it before parsing."]
    return ["- No candidate: inspect the PDF by hand before going further."]


def extract_one(pdf: Path, out: Path, ocr_lang: str) -> list[str]:
    """Extract one PDF and return its section of the report."""
    results, seconds, confidence, no_text, total = {}, {}, {}, [], 0
    methods = dict(EXTRACTORS)
    if ocr_lang:
        methods["ocr"] = None
    for name, extractor in methods.items():
        start = time.monotonic()
        if name == "ocr":
            pages, confidence = ocr_pages(pdf, ocr_lang)
        else:
            pages = extractor(pdf)
        seconds[name] = time.monotonic() - start
        write_pages(out / name, dict(enumerate(pages, 1)))
        (out / f"sample_{name}.txt").write_text(middle_sample(pages), encoding="utf-8")
        results[name] = stats(pages)
        if name == "pymupdf":
            total = len(pages)
            no_text = [n for n, t in enumerate(pages, 1)
                       if sum(not c.isspace() for c in t) < MIN_TEXT_CHARS]

    report = [f"## {pdf.name}", "",
              f"Pages: {total}. Little or no text layer: {len(no_text)} {no_text}", "",
              "### Comparison", "",
              "| Method | Seconds | Characters | Arabic share of letters | Unreadable | Verdict |",
              "|---|---|---|---|---|---|"]
    for name, r in results.items():
        share = r["arabic"] / r["letters"] if r["letters"] else 0
        report.append(f"| {name} | {seconds[name]:.1f} | {r['chars']} | {share:.0%} | "
                      f"{r['unreadable']} | {verdict(r, ocr_lang)} |")
    report += ["", "### Analysis", ""] + analyse(results, ocr_lang)

    if confidence:
        low = sorted((c, n) for n, c in confidence.items() if c < LOW_CONFIDENCE)
        mean = sum(confidence.values()) / len(confidence)
        report += ["", "### OCR review queue", "",
                   f"- Mean page confidence: {mean:.1f}/100 over {len(confidence)} pages with words.",
                   f"- Pages below {LOW_CONFIDENCE}: {len(low)}.",
                   "- Lowest pages (check these first): "
                   + ", ".join(f"p{n} ({c:.0f})" for c, n in sorted(
                       (c, n) for n, c in confidence.items())[:10]),
                   "- Confidence is Tesseract's own estimate, not measured accuracy."]
    return report + [""]


def extract(ocr_lang: str = "", raw_dir: Path | None = None, out_dir: Path | None = None) -> bool:
    """Extract every PDF listed in the manifest. Returns True if all succeeded."""
    raw_dir = raw_dir or ROOT / "data" / "raw"
    out_dir = out_dir or ROOT / "data" / "interim" / "extraction_test"
    manifest = raw_dir / "manifest.csv"
    if not manifest.exists():
        log.error("no manifest: run the acquire stage first")
        return False
    with manifest.open(encoding="utf-8", newline="") as handle:
        names = list(dict.fromkeys(row["local_file"] for row in csv.DictReader(handle)))
    if not names:
        log.error("the manifest lists no files")
        return False

    out_dir.mkdir(parents=True, exist_ok=True)
    report, ok = ["# Extraction report", ""], True
    for name in names:
        try:
            report += extract_one(raw_dir / name, out_dir / Path(name).stem, ocr_lang)
            log.info("%s: extracted", name)
        except Exception as exc:  # one bad PDF must not stop the others
            log.error("%s: %s", name, exc)
            report += [f"## {name}", "", f"- FAILED: {exc}", ""]
            ok = False
    (out_dir / "report.md").write_text("\n".join(report), encoding="utf-8")
    log.info("report: %s", out_dir / "report.md")
    return ok


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if extract(*sys.argv[1:2]) else 1)