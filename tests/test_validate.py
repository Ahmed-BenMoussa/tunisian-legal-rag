"""Article texts copied from the OCR output of the Personal Status Code PDF."""
from legalrag.config import language_settings
from legalrag.ingest.validate import DEFAULTS, check_articles

ART_84 = "الفصل 84.- إذا كان للمفقود وكيل قبل غيابه لا ينعزل الوكيل إلا بعد الحكم\nبالفقدان."
ART_86 = "الفصل 86.- إذا مات اثنان ولم يعلم أيهما مات أولا فلا استحقاق لأحدهما فى"


def article(label, text):
    return {"article_id": f"d:{label}", "doc_id": "d", "article_label": label,
            "page_start": 19, "chapter_path": [], "text_raw": text}


def run(*articles):
    return check_articles(list(articles), language_settings("ar"), DEFAULTS)


def test_reports_missing_number():
    errors, warnings = run(article("84", ART_84), article("86", ART_86))
    assert not errors
    assert any("missing 85" in w for w in warnings)


def test_reports_duplicate_id():
    errors, _ = run(article("84", ART_84), article("84", ART_84))
    assert any("duplicate id" in e for e in errors)
