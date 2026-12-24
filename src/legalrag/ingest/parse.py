"""Rule-based article splitter. Markers and bis/ter forms come from config/languages.yaml. Output: articles with chapter_path, article_label, article_seq."""

def split_articles(pages: list[str], lang: str) -> list[dict]:
    raise NotImplementedError
