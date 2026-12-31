"""Article 87, copied from the OCR output of page 19 of the Personal Status Code."""
from legalrag.config import language_settings
from legalrag.index.split import split_article
from legalrag.text.normalize import normalize

ART_87 = """الفصل 87.- يؤدى من التركة بحسب الترتيب الآتي :
أ الحقوق المتعلقة بعين التركة.
ب مصاريف التجهيز والدفن.
ج ‏ الديون الثابتة في الذمة.
د . الوصية الصحيحة النافذة.
ه ‏ الميراث.
فإذا لم يوجد ورثة آلت التركة أو ما بقي منها إلى صندوق الدولة."""


def test_parts_rebuild_the_article():
    parts = split_article(ART_87, 120)
    assert len(parts) > 1
    assert "".join(parts) == ART_87


def test_short_article_is_not_split():
    assert split_article(ART_87, 5000) == [ART_87]


def test_normalization_unifies_alef():
    result = normalize(ART_87, language_settings("ar")["normalize"])
    assert "أ" not in result and "\n" not in result
