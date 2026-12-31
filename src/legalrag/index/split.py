"""Cut long articles into parts. Joined together, the parts give back the article."""
import re

# A new numbered or lettered item: "1)", "2 -", "أ ـ", "هـ ."
ITEM = re.compile(r"^\s*(?:\d{1,2}|[أ-ي]|هـ)\s*[-ـ.)]\s")
SENTENCE_END = (".", ":", "؛", "!", "؟")


def units(text: str) -> list[str]:
    """Items and sentences. OCR line breaks alone are not boundaries."""
    result: list[str] = []
    for line in text.splitlines(keepends=True):
        if not result or ITEM.match(line) or result[-1].rstrip().endswith(SENTENCE_END):
            result.append(line)
        else:
            result[-1] += line
    return result


def split_article(text: str, max_chars: int) -> list[str]:
    """Group neighbouring units up to max_chars. A single longer unit stays whole."""
    if len(text) <= max_chars:
        return [text]
    parts = [""]
    for unit in units(text):
        if parts[-1] and len(parts[-1]) + len(unit) > max_chars:
            parts.append("")
        parts[-1] += unit
    return parts
