"""The build (sv_pdl/localpdf/build.py) on a stub typesetter and invented data: the inside margin is
set again until it matches the page count, a short book is padded, a long one is also built as
volumes with covers, every printable file gets a cover, every finished file's margins are measured
and a breach makes it not printable, and the report says so. No Typst: the stub writes blank pages,
as many as the data and the margin imply; the measurer is a stub too, or pdftotext's output parsed."""
import json
import os
import tempfile
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase, override_settings

from pypdf import PdfReader, PdfWriter

from sv_pdl.localpdf import build, cache, document, printrules


def text(urn, path):
    return SimpleNamespace(urn=urn, metadata=SimpleNamespace(path=path), label="x", ancestors=lambda: [])


def meta():
    return {"title": "On Nothing", "author": "Nobody", "src_lang": "grc", "tgt_lang": "eng", "src_lang_name": "Greek", "tgt_lang_name": "English",
            "src_label": "g", "tgt_label": "e", "src_urn": "urn:g", "tgt_urn": "urn:e", "src_source": "", "tgt_source": "", "src_licence": "", "tgt_licence": "",
            "translator": "kit", "quality": "Quality record.", "project": "", "labels": ["book", "chapter"], "generated": "2026-01-01", "page": "half-letter", "bilingual": True}


def units(n_books, per_book, words):
    return [{"ref": f"{b}.{i}", "path": [str(b), str(i)], "src": ["w"] * words, "tgt": ["w"] * words, "notes_src": [], "notes_tgt": [],
             "heads_src": [], "heads_tgt": [], "book_start": i == 1} for b in range(1, n_books + 1) for i in range(1, per_book + 1)]


class StubTypst:
    """Pages = base + 42 per passage (+ 5 when the gutter is over 16 mm, the 0.625 in band: a wider margin adds pages); the cover one page."""
    def __init__(self, base=5):
        self.base, self.calls = base, []

    def __call__(self, d, timeout=None, main="edition.typ", out="out.pdf"):
        self.calls.append(main)
        w = PdfWriter()
        if main == "cover.typ":
            w.add_blank_page(width=100, height=100)
        else:
            data = json.load(open(os.path.join(d, "passages.json")))
            self.margins = data["meta"]["margins"]
            n = self.base + 42 * len(data["units"]) + (5 if data["meta"]["gutter_mm"] >= 16 else 0) + data["meta"].get("pad_pages", 0)
            for _ in range(n):
                w.add_blank_page(width=396, height=612)
        with open(os.path.join(d, out), "wb") as f:
            w.write(f)
        return 0.01


GOOD_MARGINS = {"inside": 1.0, "outside": 0.504, "top": 0.57, "bottom": 0.66}    # a measurement every rule accepts, whatever the gutter

BBOX = """<?xml version="1.0"?>
<html><body>
<doc>
<page width="396.000000" height="612.000000">
  <word xMin="300.0" yMin="40.0" xMax="340.0" yMax="50.0">title</word>
</page>
<page width="396.000000" height="612.000000">
  <word xMin="38.880000" yMin="60.0" xMax="100.0" yMax="70.0">verso</word>
  <word xMin="200.0" yMin="500.0" xMax="356.0" yMax="560.0">text</word>
</page>
<page width="396.000000" height="612.000000">
</page>
<page width="396.000000" height="612.000000">
  <word xMin="39.0" yMin="62.0" xMax="376.0" yMax="72.0">recto-wide</word>
</page>
</doc>
</body></html>
"""


class BuildTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.left = text("urn:cts:greekLit:tlg0001.tlg001.test-grc1", os.path.join(self.tmp.name, "g.xml"))
        self.right = text("urn:cts:greekLit:tlg0001.tlg001.kit-eng1", os.path.join(self.tmp.name, "e.xml"))
        for t in (self.left, self.right):
            open(t.metadata.path, "w").write("<TEI/>")
        self.settings = override_settings(PDF_CACHE_DIR=os.path.join(self.tmp.name, "cache"), PDF_CACHE_MAX_MB=10000)
        self.settings.enable()

    def tearDown(self):
        self.settings.disable()
        self.tmp.cleanup()

    def run_build(self, data, stub, measure=None):
        with mock.patch.object(document, "build_data", return_value=(data, {"units": len(data["units"]), "builder": document.TEMPLATE_VERSION})):
            return build.build(self.left, self.right, compile=stub, measure=measure or (lambda path: GOOD_MARGINS))

    def test_the_gutter_is_set_again_until_it_matches_the_page_count(self):
        stub = StubTypst(base=5)
        report = self.run_build({"meta": meta(), "units": units(1, 7, 10)}, stub)      # 299 pages: the half-inch gutter (KDP's 0.375 band lifted to it) is right first time
        self.assertEqual((report["pages"], report["print"]["gutter_in"]), (299, 0.5))
        self.assertEqual(stub.calls, ["edition.typ", "cover.typ"])
        self.assertEqual(report["print"]["status"], "printable")
        self.assertEqual(stub.margins, printrules.margins_mm(299))                                 # the template is given all four margins, the inside the gutter
        self.assertEqual(stub.margins["inside"], printrules.margins_mm(299)["inside"])                 # the inside the rule gives, never under the gutter
        self.assertGreaterEqual(stub.margins["inside"], printrules.gutter_mm(299))
        self.assertEqual((report["print"]["margin_min_in"], report["print"]["margins_in"]), (0.5, GOOD_MARGINS))
        p = cache.paths(cache.key(self.left, self.right))
        self.assertTrue(os.path.isfile(p["pdf"]) and os.path.isfile(p["cover"]))
        self.assertEqual(report["volumes"], [])
        self.assertEqual(report["covers"], "Book 1")                                       # the range the book holds, which tells apart the books of a work kept in several edition files
        for f in ("pdf", "cover"):                                                          # the same key builds again
            os.remove(p[f])
        stub = StubTypst(base=5)
        report = self.run_build({"meta": meta(), "units": units(1, 8, 10)}, stub)      # 341 pages at the half-inch gutter, 346 at the wider one that count asks for
        self.assertEqual((report["pages"], report["print"]["gutter_in"]), (346, 0.625))   # 346 pages: the 301–500 band
        self.assertEqual(stub.calls, ["edition.typ", "edition.typ", "cover.typ"])          # guess (few words), 341 -> 0.625 in, stable
        self.assertEqual(stub.margins["inside"], printrules.margins_mm(346)["inside"])
        self.assertGreaterEqual(stub.margins["inside"], printrules.gutter_mm(346))                  # the wider band's gutter is still under the equal margin

    def test_a_short_book_is_padded_to_the_minimum_whatever_its_length(self):
        report = self.run_build({"meta": meta(), "units": units(1, 1, 10)}, StubTypst(base=-22))   # 20 pages
        self.assertEqual((report["pages"], report["print"]["padded"], report["print"]["status"]), (24, 4, "printable (4 pages added, each marked as left blank)"))
        self.assertEqual(len(PdfReader(cache.paths(cache.key(self.left, self.right))["pdf"]).pages), 24)
        for f in ("pdf", "cover"):                                                                 # the same key builds again: clear the first run's files
            os.remove(cache.paths(cache.key(self.left, self.right))[f])
        report = self.run_build({"meta": meta(), "units": units(1, 1, 10)}, StubTypst(base=-32))   # 10 pages: 14 marked pages bring it to 24
        self.assertEqual((report["pages"], report["print"]["padded"]), (24, 14))
        self.assertTrue(report["print"]["cover"])

    def test_a_long_book_is_also_built_as_volumes_with_covers(self):
        stub = StubTypst(base=5)
        report = self.run_build({"meta": meta(), "units": units(4, 10, 10)}, stub)      # 1690 pages: four books of 425
        self.assertEqual(report["pages"], 1690)
        self.assertEqual(report["print"]["status"], "over 828 pages: printable as 4 volumes")
        self.assertEqual([(v["n"], v["of"], v["label"], v["pages"], v["units"], v["gutter_in"]) for v in report["volumes"]],
                         [(n, 4, f"Book {n}", 430, 10, 0.625) for n in range(1, 5)])
        k = cache.key(self.left, self.right)
        for n in range(1, 5):
            vp = cache.paths(k, volume=n)
            self.assertEqual(len(PdfReader(vp["pdf"]).pages), 430)
            self.assertTrue(os.path.isfile(vp["cover"]))
        self.assertFalse(os.path.isfile(cache.paths(k)["cover"]))                      # the whole is not a printable file: no cover
        self.assertEqual(stub.calls.count("cover.typ"), 4)

    def test_a_book_left_with_a_failed_builds_report_is_set_again(self):
        """Two builders on one volume: one's book was in place when an error struck (an eviction's, say)
        and its report became the error's. That entry is not a finished build: the next build clears
        it and sets the book again instead of handing the error on; a book without a report likewise."""
        p = cache.paths(cache.key(self.left, self.right))
        os.makedirs(os.path.dirname(p["pdf"]), exist_ok=True)
        open(p["pdf"], "wb").write(b"%PDF-1.7 old")
        open(p["cover"], "wb").write(b"%PDF-1.7 old cover")
        json.dump({"error": "[Errno 2] No such file or directory: 'x.cover.pdf'", "left": "l", "right": "r"}, open(p["report"], "w"))
        self.assertFalse(build.finished(p))
        stub = StubTypst(base=-22)
        report = self.run_build({"meta": meta(), "units": units(1, 1, 10)}, stub)
        self.assertEqual((report["pages"], report.get("error")), (24, None))
        self.assertEqual(stub.calls, ["edition.typ", "edition.typ", "cover.typ"])
        self.assertEqual(json.load(open(p["report"]))["pages"], 24)
        self.assertNotEqual(open(p["pdf"], "rb").read(), b"%PDF-1.7 old")
        self.assertTrue(build.finished(p))
        os.remove(p["report"])                                                                     # a book without its report: set again too
        self.assertFalse(build.finished(p))
        self.assertEqual(self.run_build({"meta": meta(), "units": units(1, 1, 10)}, StubTypst(base=-22))["pages"], 24)
        self.assertTrue(build.finished(p))

    def test_an_evictions_trouble_after_the_book_is_in_place_is_not_the_books_failure(self):
        with mock.patch.object(cache, "evict", side_effect=OSError("taken by another builder")):
            report = self.run_build({"meta": meta(), "units": units(1, 1, 10)}, StubTypst(base=-22))
        p = cache.paths(cache.key(self.left, self.right))
        self.assertEqual((report["pages"], json.load(open(p["report"]))["pages"]), (24, 24))
        self.assertTrue(os.path.isfile(p["pdf"]) and not os.path.exists(p["building"]))

    def test_a_measured_breach_of_a_margin_makes_the_file_not_printable_and_a_volume_likewise(self):
        bad = {**GOOD_MARGINS, "outside": 0.276}
        report = self.run_build({"meta": meta(), "units": units(1, 1, 10)}, StubTypst(base=-22), measure=lambda path: bad)
        self.assertEqual(report["print"]["status"], "ink inside the margin (outside 0.28 in, under 0.5 in): not printable")
        self.assertEqual(report["print"]["margins_in"], bad)
        self.assertFalse(report["print"]["cover"])                                                  # not printable: no cover
        for f in ("pdf",):
            os.remove(cache.paths(cache.key(self.left, self.right))[f])
        # a long book: each volume is measured and judged on its own
        report = self.run_build({"meta": meta(), "units": units(4, 10, 10)}, StubTypst(base=5), measure=lambda path: bad if "vol2" in path else GOOD_MARGINS)
        self.assertEqual([v["status"] for v in report["volumes"]], ["printable", "ink inside the margin (outside 0.28 in, under 0.5 in): not printable", "printable", "printable"])
        self.assertEqual(report["volumes"][1]["margins_in"], bad)
        # nothing measured (no pdftotext): the report says so and the book is judged on the rest
        for f in ("pdf",):
            os.remove(cache.paths(cache.key(self.left, self.right))[f])
        report = self.run_build({"meta": meta(), "units": units(1, 1, 10)}, StubTypst(base=-22), measure=lambda path: None)
        self.assertEqual((report["print"]["status"], report["print"]["margins_in"]), ("printable (4 pages added, each marked as left blank)", None))

    def test_the_ink_is_measured_from_pdftotexts_word_boxes_by_page_parity(self):
        class R:
            returncode = 0
            stdout = BBOX
        with mock.patch.object(build.subprocess, "run", return_value=R()) as run:
            m = build.ink_margins_in("/x/out.pdf", pdftotext="pdftotext")
        self.assertEqual(run.call_args[0][0], ["pdftotext", "-bbox", "/x/out.pdf", "-"])
        # page 1 (recto): outer = right = (396-340)/72 = 0.778, inner = left = 300/72; page 2 (verso): outer = left 38.88/72 = 0.54,
        # inner = right = (396-356)/72 = 0.556; page 3 blank, skipped; page 4 (verso): outer = left = 39/72 = 0.542, inner = right = (396-376)/72 = 0.278
        self.assertEqual(m, {"inside": 0.278, "outside": 0.54, "top": round(40 / 72, 3), "bottom": round((612 - 560) / 72, 3)})
        self.assertEqual(printrules.margin_faults(m, 0.5), ["inside 0.28 in, under 0.5 in"])
        with mock.patch.object(build.subprocess, "run", side_effect=FileNotFoundError("pdftotext")):
            self.assertIsNone(build.ink_margins_in("/x/out.pdf"))                                 # no measurer: None, never a failure
        class Bad:
            returncode = 1
            stdout = ""
        with mock.patch.object(build.subprocess, "run", return_value=Bad()):
            self.assertIsNone(build.ink_margins_in("/x/out.pdf"))

    def test_the_cover_data_follows_the_printers_rules(self):
        c = build.cover_data(meta(), 100)
        self.assertEqual((c["trim_w"], c["trim_h"], c["bleed"], c["safe"], c["spine"]), (5.5, 8.5, 0.125, 0.5, printrules.spine_in(100)))   # the cover's text keeps the half inch too
        self.assertEqual(c["spine_text"], "Nobody · On Nothing")                       # 100 pages: spine text allowed (from 79)
        self.assertEqual(build.cover_data(meta(), 60)["spine_text"], "")               # under 79: none
        self.assertEqual(build.cover_data(meta(), 300, {"n": 2, "of": 3, "label": "Books 4–6"})["volume"], "Books 4–6")   # the range tells the volumes apart
        self.assertIn("Quality record.", c["back"][0])
