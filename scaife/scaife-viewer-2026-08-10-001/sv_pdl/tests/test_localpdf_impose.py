"""The sheets output (sv_pdl/localpdf/impose.py): one landscape sheet per spread, the title
page alone on the right of the first."""
import os
import tempfile

from django.test import SimpleTestCase

from pypdf import PdfReader, PdfWriter

from sv_pdl.localpdf import impose


class ImposeTests(SimpleTestCase):
    def test_pairs(self):
        self.assertEqual(impose.sheet_pairs(7), [(None, 0), (1, 2), (3, 4), (5, 6)])
        self.assertEqual(impose.sheet_pairs(8), [(None, 0), (1, 2), (3, 4), (5, 6), (7, None)])
        self.assertEqual(impose.sheet_pairs(1), [(None, 0)])

    def test_seven_a5_pages_make_four_a4_landscape_sheets(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "pages.pdf"), os.path.join(d, "sheets.pdf")
            w = PdfWriter()
            for _ in range(7):
                w.add_blank_page(width=419.53, height=595.28)
            w.add_metadata({"/Title": "Nobody, On Nothing"})
            with open(src, "wb") as f:
                w.write(f)
            self.assertEqual(impose.sheets(src, dst), 4)
            r = PdfReader(dst)
            self.assertEqual(len(r.pages), 4)
            self.assertAlmostEqual(float(r.pages[0].mediabox.width), 2 * 419.53, places=1)
            self.assertAlmostEqual(float(r.pages[0].mediabox.height), 595.28, places=1)
            self.assertEqual(r.metadata.title, "Nobody, On Nothing")
