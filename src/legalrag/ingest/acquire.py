
"""Stage 1 of ingestion: get the source PDFs and record them in a manifest.

Rules:
- data/raw is immutable: an existing PDF is never overwritten.
- Existing files are not downloaded again.
- A PDF placed in data/raw by hand is registered like a downloaded one.
- Problems are logged and reported, never silently fixed.

Run: python -m legalrag.ingest.acquire
"""
from __future__ import annotations

import csv
import hashlib
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib import error, parse, request, robotparser

import yaml

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3] if len(Path(__file__).resolve().parents) > 3 else Path.cwd()
MANIFEST_FIELDS = [
    "code_id", "language", "local_file", "source_url",
    "sha256", "size_bytes", "acquired_at", "method",
]
USER_AGENT = "legalrag-student-project/0.1"
DELAY_SECONDS = 5.0
TIMEOUT_SECONDS = 60
MAX_BYTES = 100 * 1024 * 1024


class AcquireError(Exception):
    """A problem with one document; the others are still processed."""


def load_codes(path: Path) -> list[dict]:
    """Read codes.yaml. Accepts `codes:` as a list or as a mapping keyed by code_id."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    codes = data.get("codes") or []
    if isinstance(codes, dict):
        codes = [{"code_id": key, **(value or {})} for key, value in codes.items()]
    return codes


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def encode_url(url: str) -> str:
    """Percent-encode Arabic characters and spaces, keeping existing escapes."""
    return parse.quote(url, safe=":/?&=#%+,;@!$'()*[]~")


class Downloader:
    def __init__(self, delay: float = DELAY_SECONDS):
        self.delay = delay
        self._last_request = 0.0
        self._robots: dict[str, robotparser.RobotFileParser] = {}

    def _open(self, url: str):
        wait = self.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()
        req = request.Request(url, headers={"User-Agent": USER_AGENT})
        return request.urlopen(req, timeout=TIMEOUT_SECONDS)

    def _allowed(self, url: str) -> bool:
        parts = parse.urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rules = robotparser.RobotFileParser()
            try:
                with self._open(base + "/robots.txt") as response:
                    rules.parse(response.read().decode("utf-8", "replace").splitlines())
            except error.HTTPError as exc:
                if exc.code == 401 or exc.code >= 500:
                    raise AcquireError(f"robots.txt returned HTTP {exc.code}") from exc
                rules.parse([])  # no robots.txt: nothing is disallowed
            self._robots[base] = rules
        return self._robots[base].can_fetch(USER_AGENT, url)

    def download(self, url: str, target: Path) -> None:
        if parse.urlsplit(url).scheme not in ("http", "https"):
            raise AcquireError(f"not an http(s) URL: {url}")
        url = encode_url(url)
        partial = target.with_name(target.name + ".part")
        try:
            if not self._allowed(url):
                raise AcquireError("robots.txt disallows this URL")
            with self._open(url) as response, partial.open("wb") as out:
                expected = response.headers.get("Content-Length")
                size = 0
                while block := response.read(65536):
                    size += len(block)
                    if size > MAX_BYTES:
                        raise AcquireError("file is larger than the size limit")
                    out.write(block)
            if expected and size != int(expected):
                raise AcquireError(f"incomplete download: {size} of {expected} bytes")
            check_pdf(partial)
            os.replace(partial, target)
        except OSError as exc:  # includes URLError, HTTPError and timeouts
            raise AcquireError(f"download failed: {exc}") from exc
        finally:
            partial.unlink(missing_ok=True)


def check_pdf(path: Path) -> None:
    with path.open("rb") as handle:
        if b"%PDF-" not in handle.read(1024):
            raise AcquireError("not a PDF (often an HTML error or landing page)")


def read_manifest(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise ValueError(f"{path} header is {reader.fieldnames}, expected {MANIFEST_FIELDS}")
        return list(reader)


def append_manifest(path: Path, row: dict) -> None:
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
        if new:
            writer.writeheader()
        writer.writerow(row)


def acquire_one(entry: dict, raw_dir: Path, manifest: Path, downloader: Downloader) -> str:
    code_id = entry.get("code_id") or entry.get("id")
    local_file = entry.get("local_file")
    url = (entry.get("source_url") or "").strip()
    if not code_id or not local_file:
        raise AcquireError("code_id and local_file are required in codes.yaml")

    name = Path(local_file).name
    target = raw_dir / name
    rows = read_manifest(manifest)
    known = next((r for r in reversed(rows) if r["local_file"] == name), None)

    if target.exists():
        check_pdf(target)
        digest = sha256_of(target)
        if known:
            if known["sha256"] != digest:
                raise AcquireError(f"{name} changed since it was recorded (hash mismatch)")
            if url and known["source_url"] != url:
                raise AcquireError(
                    f"source_url differs from the manifest for {name}; "
                    "use a new local_file for a new version"
                )
            return "unchanged"
        method = "manual"
    else:
        if known:
            raise AcquireError(f"{name} is in the manifest but missing from data/raw")
        if not url:
            raise AcquireError(f"no source_url, and {name} is not in data/raw")
        downloader.download(url, target)
        digest = sha256_of(target)
        method = "download"

    duplicate = next((r for r in rows if r["sha256"] == digest), None)
    if duplicate:
        log.warning("%s is byte-identical to %s: check the URLs", name, duplicate["local_file"])

    append_manifest(manifest, {
        "code_id": code_id,
        "language": entry.get("language", ""),
        "local_file": name,
        "source_url": url,
        "sha256": digest,
        "size_bytes": target.stat().st_size,
        "acquired_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": method,  # for "manual", acquired_at is the registration time
    })
    return "downloaded" if method == "download" else "registered"


def acquire(config_path: Path | None = None, raw_dir: Path | None = None,
            delay: float = DELAY_SECONDS) -> bool:
    """Acquire every code in the config. Returns True only if all succeeded."""
    config_path = config_path or ROOT / "config" / "codes.yaml"
    raw_dir = raw_dir or ROOT / "data" / "raw"
    codes = load_codes(config_path)
    if not codes:
        log.error("no codes found in %s", config_path)
        return False

    raw_dir.mkdir(parents=True, exist_ok=True)
    downloader = Downloader(delay)
    ok = True
    for entry in codes:
        label = entry.get("code_id") or entry.get("id") or "?"
        try:
            status = acquire_one(entry, raw_dir, raw_dir / "manifest.csv", downloader)
            log.info("%s: %s", label, status)
        except AcquireError as exc:
            log.error("%s: %s", label, exc)
            ok = False
    return ok


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if acquire() else 1)