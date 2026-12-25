"""Right-to-left languages in the reader (local change).

Upstream renders only Hebrew (`heb`) and Farsi (`fa`) right to left. The translate_kit exports
an Arabic edition (`ara`, ISO 639-2), so the set gains Arabic, Aramaic, Persian and Syriac, and
the human-readable language table names them (README, section 8).
"""
from unittest import mock

from django.test import SimpleTestCase

from scaife_viewer.core.cts.collections import Text


class _Meta:
    def __init__(self, lang):
        self.lang = lang


def _text(lang):
    t = Text.__new__(Text)
    t.metadata = _Meta(lang)
    return t


class RtlTests(SimpleTestCase):
    def test_arabic_is_right_to_left(self):
        for lang in ("ara", "heb", "fa", "per", "syc", "arc"):
            self.assertTrue(_text(lang).rtl, lang)

    def test_left_to_right_languages_unchanged(self):
        for lang in ("grc", "lat", "eng", "ger", "fre"):
            self.assertFalse(_text(lang).rtl, lang)

    def test_human_names(self):
        self.assertEqual(_text("ara").human_lang, "Arabic")
        self.assertEqual(_text("grc").human_lang, "Greek")
        self.assertEqual(_text("xyz").human_lang, "xyz")
