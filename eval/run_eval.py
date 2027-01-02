"""Score retrieval on eval/questions.csv. Run: python eval/run_eval.py

expected_articles holds `section:label` values (such as s02:18), separated by `|`.
Unanswerable questions are listed but not scored until abstention exists.
"""
import csv
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime

from legalrag.config import ROOT
from legalrag.db import DB_PATH
from legalrag.query.retrieve import search

EVAL_DIR = ROOT / "eval"
REPORTS = EVAL_DIR / "reports"
CUTOFFS = (1, 3, 5)


def score(found: list[str], expected: list[str]) -> dict:
    """recall@k: share of expected articles in the top k. mrr: 1 / first hit's rank."""
    result = {f"recall@{k}": len(set(found[:k]) & set(expected)) / len(expected)
              for k in CUTOFFS}
    result["mrr"] = next((1 / rank for rank, a in enumerate(found, 1) if a in expected), 0.0)
    return result


def table(groups: dict[str, list[dict]]) -> list[str]:
    names = [f"recall@{k}" for k in CUTOFFS] + ["mrr"]
    lines = ["| Group | Questions | " + " | ".join(names) + " |", "|---" * (len(names) + 2) + "|"]
    for group, rows in groups.items():
        means = [f"{sum(r[n] for r in rows) / len(rows):.2f}" for n in names]
        lines.append(f"| {group} | {len(rows)} | " + " | ".join(means) + " |")
    return lines


def main() -> int:
    if not DB_PATH.exists():
        print("no database: run `legalrag index` first")
        return 1
    with (EVAL_DIR / "questions.csv").open(encoding="utf-8-sig", newline="") as handle:
        questions = list(csv.DictReader(handle))
    connection = sqlite3.connect(DB_PATH)
    known = {row[0] for row in connection.execute("SELECT article_id FROM articles")}
    groups, traces, misses, errors = defaultdict(list), [], [], []

    for q in questions:
        answerable = q["answerable"].strip().lower() == "true"
        expected = [f"{q['expected_code']}:{q['language']}:{a.strip()}"
                    for a in q["expected_articles"].split("|") if a.strip()]
        unknown = [a for a in expected if a not in known]
        if unknown or (answerable and not expected):
            errors.append(f"{q['id']}: missing or unknown expected article {unknown}")
            continue
        results = search(connection, q["question"], max(CUTOFFS), q["language"])
        found = [r["article_id"] for r in results]
        traces.append({**q, "retrieved": found, "scores": [r["score"] for r in results]})
        if not answerable:
            continue
        values = score(found, expected)
        for group in ("all", f"code: {q['expected_code']}", f"category: {q['category']}"):
            groups[group].append(values)
        if values["recall@5"] < 1:
            misses.append(f"- {q['id']} {q['question']}: expected {expected}, got {found}")
    connection.close()

    REPORTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (REPORTS / f"traces-{stamp}.jsonl").write_text(
        "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in traces), encoding="utf-8")
    report = ["# Retrieval evaluation", "", f"Run: {stamp}", "", *table(groups), "",
              "## Missed in top 5", "", *misses, "", "## Question errors", "",
              *[f"- {e}" for e in errors]]
    (REPORTS / f"report-{stamp}.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
