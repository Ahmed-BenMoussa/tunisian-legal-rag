"""Find references from one article to another article of the same document."""
import re


def find_references(text: str, markers: list[str]) -> list[str]:
    """Article numbers mentioned in the text, without the article's own opening.

    "الفصل 5 من هذه المجلة" counts; "الفصل 5 من القانون عدد..." points to another
    text and is skipped. Plural lists ("الفصول 3 و4") are not handled yet.
    """
    names = "|".join(map(re.escape, markers))
    pattern = rf"(?:{names})\s+(\d+)(?!\d)(?!\s+من\s+(?!هذه|هذا))"
    own = re.match(rf"\W{{0,3}}(?:{names})\s+\S+", text)
    return re.findall(pattern, text[own.end() if own else 0:])
