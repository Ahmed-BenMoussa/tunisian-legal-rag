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
