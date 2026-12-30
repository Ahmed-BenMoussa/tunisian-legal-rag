"""Stage 3 of ingestion: split the OCR text into articles.

Nothing is silently fixed or dropped: corrections come from a reviewed CSV, and
text that belongs to no article is written to a separate file.
Run: python -m legalrag.ingest.parse
"""
from __future__ import annotations

import csv
import json
import logging
import re
import sys
from dataclasses import asdict
from pathlib import Path

from legalrag.config import (CONFIG_DIR, EXTRACT_DIR, PROCESSED_DIR, language_settings,
                             load_codes, load_yaml, read_manifest)
from legalrag.schemas import Article, Document

log = logging.getLogger(__name__)


def heading_settings(code_id: str) -> dict:
    """Default heading keywords, overridden by the entry of this code."""
    data = load_yaml("headings.yaml")
    return {**data["default"], **((data.get("codes") or {}).get(code_id) or {})}


def heading_level(line: str, rules: dict) -> tuple[int, str] | None:
    """(kind, keyword) if the line looks like a group 1 heading."""
    headings = rules["headings"]
    if len(line) > headings["max_length"] or line.endswith((".", "،", ":", "؛")):
        return None
    for kind, keywords in enumerate(headings["group1"]):
        for keyword in keywords:
            if line != keyword and not line.startswith(keyword + " "):
                continue
            rest = line[len(keyword):].split()
            if rest and rest[0] in rules["cross_reference_words"]:
                return None  # "الباب من هذه المجلة" is a reference, not a heading
            return kind, keyword
    return None


def build_rules(settings: dict, headings: dict) -> dict:
    """Turn one language entry of languages.yaml into the parser's patterns."""
    markers = "|".join(map(re.escape, settings["article_markers"]))
    suffixes = "|".join(map(re.escape, settings["bis_suffixes"]))
    words = "|".join(map(re.escape, (w for w in settings["ordinal_first"] if not w.isdigit())))
    refs = "|".join(map(re.escape, settings["parse"]["cross_reference_words"]))
    article = (rf"^\W{{0,3}}(?:{markers})\s+(?P<num>{words}|\d+)"
               rf"(?:\s+(?P<suffix>{suffixes}))?(?!\d)(?!\s+(?:{refs})\s)")
    return {**settings["parse"], "article": article, "first": settings["ordinal_first"],
            "headings": headings}


def to_records(found: list[dict], code: dict, row: dict) -> tuple[list[dict], list[dict]]:
    """Give parsed articles their ids and group them into documents."""
    documents, articles, seen = {}, [], {}
    language = code["language"]
    for item in found:
        doc_id = f"{code['code_id']}:{language}:s{item['section']:02d}"
        if doc_id not in documents:
            documents[doc_id] = asdict(Document(
                doc_id=doc_id, code_id=code["code_id"],
                code_name=item["section_title"] or code[f"name_{language}"],
                language=language, source_url=row.get("source_url", ""),
                file_hash=row.get("sha256", ""), version_date=code.get("version_date", ""),
                is_authentic=code["is_authentic"]))
        article_id = f"{doc_id}:{item['article_label']}"
        seen[article_id] = seen.get(article_id, 0) + 1
        if seen[article_id] > 1:  # a repeated label must not overwrite the first one
            article_id += f"~{seen[article_id]}"
        fields = {k: v for k, v in item.items() if k not in ("section", "section_title")}
        context = "\n".join([documents[doc_id]["code_name"], *item["chapter_path"],
                             item["text_raw"]])
        articles.append(asdict(Article(article_id=article_id, doc_id=doc_id,
                                       text_context=context, **fields)))
    return list(documents.values()), articles


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        handle.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def apply_corrections(text: str, fixes: list[dict], where: str) -> str:
    """Apply reviewed corrections. Each `find` must occur exactly once on its page."""
    for fix in fixes:
        count = text.count(fix["find"])
        if count != 1:
            log.error("%s: correction %r matches %d times, skipped", where, fix["find"], count)
            continue
        text = text.replace(fix["find"], fix["replace"])
    return text


def clean_page(text: str, rules: dict) -> tuple[list[str], list[str]]:
    """Return (body lines, footnote lines), without the trailing page number."""
    lines = [s for line in text.splitlines()
             if (s := re.sub(r"[\u200e\u200f]", "", line).strip())]
    if lines and re.fullmatch(r"\d{1,4}", lines[-1]):
        lines.pop()
    # A footnote marker only counts in the lower half, so numbered lists stay in the body.
    for i in range(len(lines) // 2, len(lines)):
        if re.search(rules["footnote"], lines[i]):
            return lines[:i], lines[i:]
    return lines, []


def parse_pages(pages: list[tuple[int, list[str]]], rules: dict) -> tuple[list[dict], list[dict]]:
    """Split cleaned pages into (articles, unassigned lines)."""
    lines = [(number, line) for number, body in pages for line in body]
    articles: list[dict] = []
    loose: list[dict] = []
    path: list[tuple[int, str]] = []   # (kind, heading with its content), outermost first
    block_closed = False               # an article has followed the latest heading
    current = None
    section, title, boundary, open_heading = 1, "", False, False
    name_lines = 0   # lines already joined to the open heading

    for index, (page, line) in enumerate(lines):
        following = lines[index + 1][1] if index + 1 < len(lines) else ""
        match = re.search(rules["article"], line)
        found = None if match else heading_level(line, rules)
        if found and found[1] in rules["headings"]["weak_keywords"]:
            if open_heading and name_lines == 0:
                found = None  # "في الميراث" right under "الكتاب التاسع" is its name
            elif any(c.isdigit() for c in line) or not (re.search(rules["article"], following)
                      or heading_level(following, rules)):
                found = None
        kind = found[0] if found else None

        if match:
            is_first = match["num"] in rules["first"]
            has_earlier = any(a["section"] == section for a in articles)
            if has_earlier and (is_first or boundary):
                section += 1
                if not boundary:
                    title = ""
            boundary, open_heading, block_closed = False, False, True
            current = {
                "section": section,
                "section_title": title,
                "article_label": " ".join(filter(None, (match["num"], match["suffix"]))),
                "article_seq": sum(a["section"] == section for a in articles) + 1,
                "chapter_path": [text for _, text in path],
                "page_start": page,
                "page_end": page,
                "text_raw": line,
            }
            articles.append(current)
        elif re.search(rules["preamble"], line) or re.search(rules["closing"], line):
            if re.search(rules["preamble"], line) and not boundary:
                previous = loose[-1]["text"] if loose and loose[-1]["page"] == page else ""
                title, path = f"{previous} | {line}".strip(" |"), []
            if re.search(rules["closing"], line):
                path = []
            boundary = boundary or bool(re.search(rules["preamble"], line))
            current, open_heading = None, False
            loose.append({"page": page, "text": line})
        elif kind is not None:
            kinds = [k for k, _ in path]
            if rules["headings"]["keep_parents"]:
                if kind in kinds:  # same kind again: replace it and everything under it
                    del path[kinds.index(kind):]
            elif block_closed:
                path = []
            path.append((kind, line))
            current, open_heading, name_lines, block_closed = None, True, 0, False
        elif open_heading and re.search(rules["candidate"], line):
            open_heading = False  # damaged article marker: report it, do not absorb it
            loose.append({"page": page, "text": line})
        elif open_heading:  # join content to the heading until a group 2 marker
            path[-1] = (path[-1][0], f"{path[-1][1]} - {line}")
            name_lines += 1
        elif current:
            current["text_raw"] += "\n" + line
            current["page_end"] = page
        else:
            loose.append({"page": page, "text": line})
    return articles, loose


def heading_tree(found: list[dict]) -> list[str]:
    """Indented list of headings, each printed where it first applies."""
    lines, previous = [], (None, [])
    for article in found:
        section, path = article["section"], article["chapter_path"]
        if section != previous[0]:
            lines.append(f"- section {section}")
            previous = (section, [])
        for depth, heading in enumerate(path):
            if previous[1][:depth + 1] != path[:depth + 1]:
                lines.append(f"{'  ' * (depth + 1)}- {heading} (page {article['page_start']})")
        previous = (section, path)
    return lines


def check(articles: list[dict]) -> list[str]:
    """Numbers that look wrong. Full validation is the next stage."""
    notes, last = [], {}
    for a in articles:
        word = a["article_label"].split()[0]
        number = int(word) if word.isdigit() else 1
        previous = last.get(a["section"])
        expected = {previous, previous + 1} if previous is not None else {1}
        if number not in expected:
            notes.append(f"- section {a['section']}, page {a['page_start']}: "
                         f"`{a['article_label']}` follows {previous}")
        # Do not let one misread number (589) flag everything after it.
        if previous is None or abs(number - previous) <= 10:
            last[a["section"]] = number
    return notes


def parse() -> bool:
    """Parse the OCR text of every code in codes.yaml."""
    fixes: list[dict] = []
    corrections = CONFIG_DIR / "corrections.csv"
    if corrections.exists():
        with corrections.open(encoding="utf-8-sig", newline="") as handle:
            fixes = list(csv.DictReader(handle))

    manifest = {row["local_file"]: row for row in read_manifest()}
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    report, ok = ["# Parse report", ""], True
    for code in load_codes():
        name = Path(code["local_file"]).stem
        files = sorted((EXTRACT_DIR / name / "ocr").glob("page_*.txt"))
        if not files:
            log.error("%s: no OCR output, run `legalrag ingest extract` first", code["code_id"])
            ok = False
            continue
        rules = build_rules(language_settings(code["language"]),
                            heading_settings(code["code_id"]))
        pages, notes = [], []
        for file in files:
            number = int(file.stem.split("_")[1])
            text = apply_corrections(
                file.read_text(encoding="utf-8"),
                [f for f in fixes if f["file"] == name and int(f["page"]) == number],
                f"{name} page {number}")
            body, footnotes = clean_page(text, rules)
            pages.append((number, body))
            notes += [{"page": number, "text": line} for line in footnotes]

        found, loose = parse_pages(pages, rules)
        documents, articles = to_records(found, code, manifest.get(code["local_file"], {}))
        for suffix, rows in (("documents", documents), ("articles", articles),
                             ("unassigned", loose), ("footnotes", notes)):
            write_jsonl(PROCESSED_DIR / f"{code['code_id']}.{suffix}.jsonl", rows)

        report += [f"## {code['code_id']}", "", f"Articles: {len(articles)}", "",
                   "| Section | First page | Articles | Title (check) |", "|---|---|---|---|"]
        for s in sorted({a["section"] for a in found}):
            group = [a for a in found if a["section"] == s]
            heading = group[0]["section_title"].replace("|", "/")
            report.append(f"| {s} | {group[0]['page_start']} | {len(group)} | {heading} |")
        long = sorted({f"- page {a['page_start']}: {h[:90]}..." for a in found
                       for h in a["chapter_path"] if len(h) > 150})
        report += ["", "### Very long headings (may hide a missed article)", "", *long]
        report += ["", "### Heading tree (check against the PDF)", "", *heading_tree(found)]
        skipped = [f"- page {r['page']}: {r['text'][:80]}" for r in loose
                   if re.search(rules["candidate"], r["text"])]
        report += ["", "### Suspicious numbers", "", *check(found),
                   "", "### Article-like lines not accepted", "", *skipped, ""]
        log.info("%s: %d articles", code["code_id"], len(articles))
    (PROCESSED_DIR / "parse_report.md").write_text("\n".join(report), encoding="utf-8")
    return ok


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if parse() else 1)
