"""Excerpts copied from the OCR output of the Personal Status Code PDF."""
from legalrag.config import language_settings
from legalrag.ingest.parse import (build_rules, clean_page, heading_settings,
                                   parse_pages)

RULES = build_rules(language_settings("ar"), heading_settings("personal_status"))

PAGE = """الفصل 84.- إذا كان للمفقود وكيل قبل غيابه لا ينعزل الوكيل إلا بعد الحكم
بالفقدان.
الكتاب التاسع
في الميراث
الباب الأول
أحكام عامة
الفصل 86.- إذا مات اثنان ولم يعلم أيهما مات أولا فلا استحقاق لأحدهما فى
19"""


def test_splits_articles_and_headings():
    body, _ = clean_page(PAGE, RULES)
    articles, _ = parse_pages([(19, body)], RULES)
    assert [a["article_label"] for a in articles] == ["84", "86"]
    assert articles[0]["text_raw"].endswith("بالفقدان.")
    assert articles[1]["chapter_path"] == [
        "الكتاب التاسع - في الميراث", "الباب الأول - أحكام عامة"]


def test_page_number_is_removed():
    body, _ = clean_page(PAGE, RULES)
    assert "19" not in body


SKIPPED_LEVEL = """الكتاب الأول
الزواج!
في المراكنة
الفصل الأول.- كل من الوعد بالزواج والمواعدة به لا يعتبر زواجا ولا يقضى"""  # page 5: book, its name, then "في" directly


def test_hierarchy_follows_order_of_appearance():
    body, _ = clean_page(SKIPPED_LEVEL, RULES)
    articles, _ = parse_pages([(5, body)], RULES)
    path = articles[0]["chapter_path"]
    assert len(path) == 2
    assert path[0].startswith("الكتاب الأول - ")
    assert path[1] == "في المراكنة"


SAME_KIND = """الكتاب التاسع
في الميراث
الباب الأول
أحكام عامة
الفصل 85.- يستحق الإرث بموت المورث ولو حكما وبتحقق حياة الوارث من
الباب الثاني
في الوارثين
الفصل 89.- الوارثون نوعان : ذو فروض وذو تعصيب."""  # pages 19-20: two chapters of the same book


def test_same_kind_replaces_and_keeps_parents():
    body, _ = clean_page(SAME_KIND, RULES)
    first, second = parse_pages([(19, body)], RULES)[0]
    assert first["chapter_path"][0] == second["chapter_path"][0]
    assert first["chapter_path"][1].startswith("الباب الأول")
    assert second["chapter_path"][1].startswith("الباب الثاني")
    assert len(second["chapter_path"]) == 2


def test_keep_parents_false_discards_earlier_headings():
    rules = {**RULES, "headings": {**RULES["headings"], "keep_parents": False}}
    body, _ = clean_page(SAME_KIND, rules)
    second = parse_pages([(19, body)], rules)[0][1]
    assert len(second["chapter_path"]) == 1
    assert second["chapter_path"][0].startswith("الباب الثاني")