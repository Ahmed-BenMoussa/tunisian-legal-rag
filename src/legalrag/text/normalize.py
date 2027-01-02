"""One normalization for documents and queries. Never applied to text that is shown."""
import re
import unicodedata

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize(text: str, options: dict) -> str:
    """`options` is the `normalize` block of a language in languages.yaml."""
    text = text.translate(DIGITS)
    if options.get("strip_diacritics"):
        text = re.sub("[\u064b-\u065f\u0670]", "", text)
    if options.get("strip_tatweel"):
        text = text.replace("\u0640", "")
    if options.get("unify_alef"):
        text = re.sub("[أإآٱ]", "ا", text)
    if options.get("unify_alef_maqsura"):
        text = text.replace("ى", "ي")
    if options.get("fold_accents"):
        text = "".join(c for c in unicodedata.normalize("NFD", text)
                       if not unicodedata.combining(c))
    if options.get("lowercase"):
        text = text.lower()
    return " ".join(text.split())


PREFIXES = ("وال", "بال", "كال", "فال", "ولل", "لل", "ال", "و")
SUFFIXES = ("ها", "ان", "ات", "ون", "ين", "يه", "ية", "ه", "ة", "ي")


def light_stem(word: str) -> str:
    """Strip one common Arabic prefix and one suffix, keeping at least 3 letters."""
    for prefix in PREFIXES:
        if word.startswith(prefix) and len(word) - len(prefix) >= 3:
            word = word[len(prefix):]
            break
    for suffix in SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)]
    return word


def keywords(text: str, options: dict) -> list[str]:
    """Words for the keyword index. The same function serves chunks and queries."""
    words = re.findall(r"\w+", normalize(text, options))
    return [light_stem(w) for w in words] if options.get("light_stemming") else words
