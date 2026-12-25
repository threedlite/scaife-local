"""scripts/check-blank-pages.py: the page rule on synthetic word counts, and the file picking."""
import importlib.util
import os
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("cbp", os.path.join(HERE, "check-blank-pages.py"))
cbp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cbp)


class BlankFacingTests(unittest.TestCase):
    def test_a_blank_page_facing_text_is_found_but_not_the_front_matters_own_or_the_padding(self):
        # pages 1..11: front matter (title, imprint, about, contents, the blank before the text), then text from page 6
        counts = [30, 80, 200, 150, 0, 400, 0, 400, 390, 3, 3]
        self.assertEqual(cbp.blank_facing(counts), [7])                      # page 5 is the front matter's blank; 10 and 11 are padding
        self.assertEqual(cbp.blank_facing([30, 80, 200, 150, 0, 0, 400, 400, 390]), [6])   # a blank verso facing a recto of text
        self.assertEqual(cbp.blank_facing([30, 80, 200, 150, 0, 400, 400, 400, 390]), [])
        self.assertEqual(cbp.blank_facing([30, 80, 200, 150, 0, 400, 20]), [])             # a short facing page is not blank
        self.assertEqual(cbp.blank_facing([]), [])
        # a contents list of three pages pushes the front matter's blank to page 7 (or 9): still not a finding
        self.assertEqual(cbp.blank_facing([30, 80, 200, 150, 160, 170, 0, 400, 390, 400, 0, 400]), [11])
        self.assertEqual(cbp.blank_facing([30, 80, 200, 150, 160, 170, 180, 190, 0, 400, 390]), [])

    def test_the_words_of_a_page_are_counted_below_the_running_head(self):
        self.assertEqual(cbp.page_words("6   AUTHOR · TITLE\n\nalpha beta gamma\ndelta\n"), 4)
        self.assertEqual(cbp.page_words("\n   7\n"), 0)
        self.assertEqual(cbp.page_words(""), 0)

    def test_only_the_books_are_read_not_covers_or_volume_parts(self):
        d = tempfile.mkdtemp()
        for n in ("a.pdf", "a.cover.pdf", "a.vol1.pdf", "a.vol1.cover.pdf", "b.pdf", "INDEX.csv"):
            open(os.path.join(d, n), "wb").write(b"%PDF")
        self.assertEqual([n for n, _ in cbp.book_files(d)], ["a.pdf", "b.pdf"])
        z = os.path.join(d, "set.zip")
        with zipfile.ZipFile(z, "w") as zf:
            for n in ("pdf/a.pdf", "pdf/a.cover.pdf", "pdf/a.vol2.pdf", "tei/x.xml"):
                zf.writestr(n, b"%PDF")
        self.assertEqual([n for n, _ in cbp.book_files(z)], ["a.pdf"])


if __name__ == "__main__":
    unittest.main()
