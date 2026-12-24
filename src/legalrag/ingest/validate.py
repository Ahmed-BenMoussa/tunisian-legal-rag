"""Quality gate. Checks sequence gaps, duplicates, empty/very short/very long articles, unresolved xrefs. Writes data/processed/quality_report.md. Never auto-fixes."""

def validate(code_id: str) -> bool:
    raise NotImplementedError
