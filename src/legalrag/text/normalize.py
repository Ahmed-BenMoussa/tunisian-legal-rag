"""Per-language normalization driven by config. Arabic: strip diacritics/tatweel, unify alef variants. French: fold accents, lowercase. Same function for documents and queries."""

def normalize(text: str, lang: str) -> str:
    raise NotImplementedError
