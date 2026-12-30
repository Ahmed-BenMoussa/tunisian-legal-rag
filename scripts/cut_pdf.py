"""Keep a page range of a PDF in data/raw, minus excluded pages, overwriting it.

Usage:
    python scripts/cut_pdf.py travailArabe.pdf FIRST LAST [--exclude 4 10 40-44]

Page numbers are those of the PDF viewer, always counted on the ORIGINAL file.
The original is saved once in data/original/ and every run cuts from that copy.
"""
import argparse
import csv
import hashlib
import shutil
import sys

import pymupdf

from legalrag.config import MANIFEST_FIELDS, ORIGINAL_DIR, RAW_DIR, read_manifest


def page_range(text: str) -> range:
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)


parser = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("name", help="file name inside data/raw")
parser.add_argument("first", type=int)
parser.add_argument("last", type=int)
parser.add_argument("--exclude", nargs="+", type=page_range, default=[],
                    help="pages or ranges, such as 4 10 40-44")
args = parser.parse_args()

target, original = RAW_DIR / args.name, ORIGINAL_DIR / args.name
if not original.exists():
    if not target.exists():
        sys.exit(f"not found: {target}")
    original.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, original)

excluded = {page for pages in args.exclude for page in pages}
with pymupdf.open(original) as doc:
    total = len(doc)
    if not 1 <= args.first <= args.last <= total:
        sys.exit(f"need 1 <= FIRST <= LAST <= {total}")
    keep = [p - 1 for p in range(args.first, args.last + 1) if p not in excluded]
    if not keep:
        sys.exit("every page is excluded")
    doc.select(keep)
    partial = target.with_name(target.name + ".part")
    doc.save(partial, garbage=3, deflate=True)
partial.replace(target)

# Record the new hash, otherwise `ingest acquire` reports a changed file.
rows = read_manifest()
for row in rows:
    if row["local_file"] == args.name:
        row["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
        row["size_bytes"] = target.stat().st_size
if rows:
    with (RAW_DIR / "manifest.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

print(f"{args.name}: kept {len(keep)} of {total} original pages")