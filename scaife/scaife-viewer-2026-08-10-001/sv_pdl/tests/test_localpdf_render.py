"""Integration: a real pair through the resolver, the stylesheet and Typst. Needs the stack
and the kit's Chariton translation in the mounted corpus (README "PDF export")."""
import os
import shutil
import tempfile

from django.conf import settings
from django.test import SimpleTestCase, tag

from pypdf import PdfReader

from scaife_viewer.core import cts

from sv_pdl.localpdf import align, document, render

GRC = "urn:cts:greekLit:tlg0554.tlg001.perseus-grc1"
ENG = "urn:cts:greekLit:tlg0554.tlg001.kit-eng1-high"
ARA = "urn:cts:arabicLit:ibnkhaldun.muqaddimah.kit-ara1"
ARA_ENG = "urn:cts:arabicLit:ibnkhaldun.muqaddimah.kit-eng1"


@tag("integration")
class RenderTests(SimpleTestCase):
    def test_chariton_whole_with_the_kit_translation(self):
        try:
            left, right = document.text_for(GRC), document.text_for(ENG)
        except cts.CollectionDoesNotExist:
            self.skipTest("Chariton pair not in the mounted corpus")
        data, report = document.build_data(left, right)
        self.assertEqual(report["labels"], ["book", "chapter", "section"])
        self.assertGreater(report["units"], 700)
        self.assertEqual(report["missing_left"], [])
        self.assertEqual(report["missing_right"], [])
        self.assertIn("Chariton", data["meta"]["author"])      # the collection's label, e.g. "Chariton of Aphrodisias"
        d = tempfile.mkdtemp()
        try:
            document.write(d, data)
            secs = render.compile(d, timeout=120)
            pages = [p.extract_text() for p in PdfReader(os.path.join(d, "out.pdf")).pages]
        finally:
            shutil.rmtree(d)
        self.assertLess(secs, 60)
        first = next(i for i, p in enumerate(pages) if "Χαρίτων" in p)
        self.assertEqual((first + 1) % 2, 0)
        self.assertIn("Chariton of Aphrodisias", pages[first + 1])
        self.assertIn("About this translation", "".join(pages[:5]))

    def test_the_muqaddimah_sets_arabic_on_the_versos(self):
        try:
            left, right = document.text_for(ARA), document.text_for(ARA_ENG)
        except cts.CollectionDoesNotExist:
            self.skipTest("Muqaddimah not in the mounted corpus")
        data, report = document.build_data(left, right)
        self.assertEqual(data["meta"]["src_lang"], "ara")
        data["units"] = data["units"][:12]
        d = tempfile.mkdtemp()
        try:
            document.write(d, data)
            render.compile(d, timeout=120)
            pages = [p.extract_text() for p in PdfReader(os.path.join(d, "out.pdf")).pages]
        finally:
            shutil.rmtree(d)
        first = next(i for i, p in enumerate(pages) if "التاريخ" in p or "ابن" in p or "المقدمة" in p)
        self.assertEqual((first + 1) % 2, 0)
