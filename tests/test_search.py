"""Article texts copied from the OCR output of the Personal Status Code PDF."""
import sqlite3

from legalrag.config import language_settings
from legalrag.db import SCHEMA
from legalrag.index.build_bm25 import fill_index
from legalrag.query.retrieve import search
from legalrag.text.normalize import keywords

ARTICLES = {
    "84": "الفصل 84.- إذا كان للمفقود وكيل قبل غيابه لا ينعزل الوكيل إلا بعد الحكم\nبالفقدان.",
    "87": "الفصل 87.- يؤدى من التركة بحسب الترتيب الآتي :\nأ الحقوق المتعلقة بعين التركة.",
}


def database():
    connection = sqlite3.connect(":memory:")
    connection.executescript(SCHEMA)
    connection.execute("INSERT INTO documents(doc_id, code_name, language, status) "
                       "VALUES ('d', 'code', 'ar', 'current')")
    for label, text in ARTICLES.items():
        connection.execute("INSERT INTO articles(article_id, doc_id, article_label, "
                           "page_start, text_raw) VALUES (?, 'd', ?, 19, ?)",
                           (label, label, text))
        connection.execute("INSERT INTO chunks VALUES (?, ?, 0, ?, '')",
                           (label, label, text))
    fill_index(connection)
    return connection


def test_prefix_does_not_hide_a_word():
    options = language_settings("ar")["normalize"]
    assert keywords("التركة", options) == keywords("تركة", options)


def test_finds_the_matching_article():
    assert search(database(), "تركة")[0]["article_id"] == "87"


def test_unknown_word_returns_nothing():
    assert search(database(), "zzzz") == []
