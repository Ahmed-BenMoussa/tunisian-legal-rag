"""Detect text layer vs scan. PDF library first, OCR fallback. Save per-page raw text to data/interim/. Models only as optional second opinion; compare against OCR."""

def has_text_layer(pdf_path: str) -> bool:
    raise NotImplementedError

def extract(pdf_path: str, out_dir: str) -> None:
    raise NotImplementedError
