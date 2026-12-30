"""Shared paths and readers for the configuration files and the manifest."""
from __future__ import annotations

import csv
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
RAW_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
EXTRACT_DIR = INTERIM_DIR / "extraction_test"
ORIGINAL_DIR = ROOT / "data" / "original"   # untouched PDFs, kept before cutting
PROCESSED_DIR = ROOT / "data" / "processed"

MANIFEST_FIELDS = [
    "code_id", "language", "local_file", "source_url",
    "sha256", "size_bytes", "acquired_at", "method",
]


def load_yaml(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8")) or {}


def load_codes(path: Path | None = None) -> list[dict]:
    """Entries of codes.yaml, each with `code_id` and a bare `local_file` name."""
    path = path or CONFIG_DIR / "codes.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    codes = []
    for entry in data.get("codes") or []:
        codes.append({**entry,
                      "code_id": entry.get("code_id") or entry.get("id"),
                      "local_file": Path(entry.get("local_file") or "").name})
    return codes


def language_settings(language: str = "") -> dict:
    """Settings of one language; defaults to the first active language."""
    data = load_yaml("languages.yaml")
    return data["languages"][language or data["active"][0]]


def read_manifest(path: Path | None = None) -> list[dict]:
    path = path or RAW_DIR / "manifest.csv"
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise ValueError(f"{path} header is {reader.fieldnames}, expected {MANIFEST_FIELDS}")
        return list(reader)
