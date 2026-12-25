"""The template (sv_pdl/localpdf/typst/edition.typ) compiled by Typst on an invented pair:
the title page is page 1, the front matter is padded so the text opens on an even page,
each spread carries the same passages on both sides, a passage longer than a page is
split and parity holds, a missing side shows a dash, the translation's notes are footnotes. Skipped where the Typst binary is
not mounted (the stack's container has it at PDF_TYPST_BIN)."""
import types
import json
import os
import shutil
import tempfile
import time
import unittest

from django.conf import settings
from django.test import SimpleTestCase

from pypdf import PdfReader

from sv_pdl.localpdf import build, document, markup, printrules, render

GREEK = "ἄλφα βῆτα γάμμα δέλτα ἔψιλον ζῆτα ἦτα θῆτα ἰῶτα κάππα".split()
ENGLISH = "alpha beta gamma delta epsilon zeta eta theta iota kappa".split()


def unit(ref, n_src, n_tgt, heads_src=(), heads_tgt=(), book_start=False):
    return {"ref": ref, "path": ref.split("."), "src": (GREEK * (n_src // 10 + 1))[:n_src], "tgt": (ENGLISH * (n_tgt // 10 + 1))[:n_tgt],
            "heads_src": list(heads_src), "heads_tgt": list(heads_tgt), "book_start": book_start}


def meta(**over):
    m = {"title": "On Nothing", "author": "Nobody", "src_lang": "grc", "tgt_lang": "eng", "src_lang_name": "Greek", "tgt_lang_name": "English",
         "src_label": "perseus-grc1", "tgt_label": "kit-eng1", "src_urn": "urn:cts:greekLit:tlg9999.tlg001.perseus-grc1", "tgt_urn": "urn:cts:greekLit:tlg9999.tlg001.kit-eng1",
         "src_source": "Opera, ed. E. Ditor, Teubner, Leipzig, 1859", "tgt_source": "", "src_licence": "CC BY-SA 4.0", "tgt_licence": "CC BY-SA 4.0",
         "translator": "translate_kit 9.9", "quality": "Quality, as judged by nobody.", "project": "Machine translation.", "labels": ["book", "section"],
         "generated": "2026-01-02", "page": "half-letter", "bilingual": True}
    m.update(over)
    return m


@unittest.skipUnless(os.path.exists(getattr(settings, "PDF_TYPST_BIN", "")), "Typst binary not mounted")
class TemplateTests(SimpleTestCase):
    def compile(self, data):
        d = tempfile.mkdtemp()
        try:
            document.write(d, data)
            render.compile(d, timeout=120)
            r = PdfReader(os.path.join(d, "out.pdf"))
            return [p.extract_text() for p in r.pages], r
        finally:
            shutil.rmtree(d)

    def test_a_line_mark_breaks_the_line(self):
        u = unit("1.1", 0, 0, book_start=True)
        u["src"] = ["Χάρων:", markup.LINE_MARK, "οὔκουν", "καθεδεῖ"]
        u["tgt"] = ["Charon:", markup.LINE_MARK, "will", "you", "not"]
        pages, _ = self.compile({"meta": meta(), "units": [u]})
        page = next(p for p in pages if "Charon:" in p)
        line = next(l for l in page.splitlines() if "Charon:" in l)
        self.assertNotIn("will", line)                                   # the label stands on a line of its own
        self.assertIn("\nwill you not", page)                             # and no space opens the next line
        self.assertTrue(document.TEMPLATE_VERSION and len(document.TEMPLATE_VERSION) == 12)

    def test_a_long_passage_number_stays_clear_of_the_page_edge(self):
        """The passage number has a column in the outer margin that begins at the safe edge, half an inch
        from the trim (printrules.MARGIN_MIN_IN, the least margin the print-on-demand services accept on
        any side), and ends a gap before the text: a long reference breaks after its dots and dashes, a
        part still wider than the column breaks anywhere, at the same size (type sizes never change), so
        no number runs off the page or into the half inch. Checked on the text positions of the compiled
        pages, the margins being those build.py writes (printrules.margins_mm)."""
        units = [unit("propositiones.1", 40, 40, book_start=True), unit("propositiones.2", 40, 40), unit("7.52–7.157", 40, 40)]
        mm = printrules.margins_mm(60)
        pages, r = self.compile({"meta": meta(labels=["part", "proposition"], gutter_mm=mm["inside"], margins=mm), "units": units})
        pw = float(r.pages[0].mediabox.width); edge = mm["edge"] * 72 / 25.4; outside = mm["outside"] * 72 / 25.4
        self.assertEqual(edge, 36.0)                                                             # half an inch
        for page in r.pages:
            items = []
            def see(text, cm, tm, fd, fs, items=items):
                if text.strip(): items.append((tm[4] * cm[0] + tm[5] * cm[2] + cm[4], fs or 0, text.strip()))
            page.extract_text(visitor_text=see)
            # the verso's number is right-aligned in the column, so its start proves its width fits: a number
            # that overflowed would start inside the safe zone; the recto's is left-aligned at the column's start
            for x, fs, text in items:
                self.assertGreaterEqual(x, edge - 0.5, (text, x))                       # nothing starts in the left safe zone
                if x > pw - outside + 72 / 25.4 and fs < 8:                              # a number in the recto's outer margin (7.5 pt or smaller; body text is 10.5 pt and may overhang the text's edge by a hanging stop)
                    self.assertGreaterEqual(x, pw - outside + mm["num_gap"] * 72 / 25.4 - 0.5, (text, x, fs))   # in the column (a line may hold several runs)
                    self.assertLess(x, pw - edge, (text, x, fs))                        # and short of the safe zone; the verso proved the width
        joined = "\n".join(pages)
        self.assertIn("7.52", joined); self.assertIn("propositiones", joined.replace("\u200b", "").replace("\n", ""))

    def test_every_page_keeps_the_half_inch_on_all_four_sides(self):
        """The measurement the build records (build.ink_margins_in, pdftotext's word boxes) on a compiled
        book with the margins build.py writes: the least distance from any ink to the trim is at least
        half an inch on every side, the inside at least the gutter, so printrules.margin_faults is empty.
        Running heads, page numbers, passage numbers and footnotes are all ink; a running head whose
        shortest form is still too wide is left out rather than set on two lines. Skipped where pdftotext
        is not installed (the image has it: Dockerfile-local)."""
        if not shutil.which(settings.PDF_PDFTOTEXT_BIN):
            self.skipTest("pdftotext not installed")
        mm = printrules.margins_mm(60)
        units = ([unit(f"{b}.{i}", 120, 150, book_start=(i == 1)) for b in (1, 2) for i in range(1, 9)] + [unit("7.52–7.157.propositiones", 40, 40)]
                 + [unit("3." + "x" * 70, 120, 150, book_start=True), unit("3." + "y" * 70, 120, 150)])   # a lexicon's entry names as ids: no form of the head fits one line
        d = tempfile.mkdtemp()
        try:
            document.write(d, {"meta": meta(labels=["book", "section"], gutter_mm=mm["inside"], margins=mm), "units": units})
            render.compile(d, timeout=120)
            m = build.ink_margins_in(os.path.join(d, "out.pdf"))
        finally:
            shutil.rmtree(d)
        self.assertIsNotNone(m)
        self.assertEqual(printrules.margin_faults(m, printrules.gutter_in(60)), [], m)
        for side in ("inside", "outside", "top", "bottom"):
            self.assertGreaterEqual(m[side], printrules.MARGIN_MIN_IN - printrules.MARGIN_TOLERANCE_IN, (side, m))

    def test_a_passage_over_several_spreads_is_paced_so_both_sides_end_together(self):
        """A passage whose translation runs five pages while its source runs one (a commentary's chapter:
        First1K's Simplicius, 50,000 words a unit) once set the whole source on the first spread and left the
        source page of every spread after it blank. The shorter side is given its share of each spread, so
        every translation page faces source text and both sides end on the same spread; the shorter page
        ends in white space, never in a smaller type."""
        pages, _ = self.compile({"meta": meta(), "units": [unit("1.1", 300, 1500, book_start=True)]})
        greek = {i for i, p in enumerate(pages) if "ἄλφα" in p or "βῆτα" in p}
        english = {i for i, p in enumerate(pages) if "alpha beta" in p or "beta gamma" in p}
        self.assertGreaterEqual(len(english), 4, english)
        self.assertEqual(greek, {i - 1 for i in english}, (sorted(greek), sorted(english)))   # every English recto faces a Greek verso, and no other page has Greek

    def test_a_side_whose_page_is_full_holds_the_other_side_on_that_spread(self):
        """A passage opening where the translation's page is already full (the passage before it ended at the
        foot of the English page while the Greek page had room: Aristotle's Parts of Animals 4.12) once set
        its whole short Greek on that spread, since nothing of the English fitted and the pacing had nothing
        to pace against; the English then ran six spreads facing blank Greek pages. Neither side now runs
        ahead on a spread the other cannot use: both start on the next spread, paced."""
        pages, _ = self.compile({"meta": meta(), "units": [unit("1.1", 20, 340, book_start=True), unit("1.2", 60, 1800)]})
        greek = {i for i, p in enumerate(pages) if "ἄλφα" in p or "βῆτα" in p}
        english = {i for i, p in enumerate(pages) if "alpha beta" in p or "beta gamma" in p}
        self.assertGreaterEqual(len(english), 5, english)
        self.assertEqual(greek, {i - 1 for i in english}, (sorted(greek), sorted(english)))

    def test_pacing_reckons_in_characters_so_a_tail_of_long_words_does_not_leave_the_other_side_short(self):
        """A source whose later words are much longer (Proclus' Greek followed by the editor's German) takes
        more pages than its word count says; paced by words, the English ran out 18 pages before the Greek's
        end and those pages faced blank ones. Paced by characters, both sides end on the same spread."""
        u = unit("1.1", 0, 500, book_start=True)
        u["src"] = ["ἄλφα"] * 300 + ["ἀλφαβηταγαμμαδελταεψιλον"] * 300
        pages, _ = self.compile({"meta": meta(), "units": [u]})
        greek = {i for i, p in enumerate(pages) if "ἄλφα" in p or "ἀλφαβητα" in p}
        english = {i for i, p in enumerate(pages) if "alpha beta" in p or "beta gamma" in p}
        self.assertGreaterEqual(len(greek), 3, greek)
        self.assertEqual(english, {i + 1 for i in greek}, (sorted(greek), sorted(english)))   # every Greek verso faces an English recto

    def test_the_page_is_the_print_trim_with_the_gutter_the_data_names(self):
        """5.5 × 8.5 in pages; the inside margin is meta.gutter_mm (printrules.gutter_mm, set by build.py
        from the page count), so a recto's text starts that far from the left edge; blank pages at the end
        (meta.pad_pages) bring a short book to the printer's minimum; a volume says so on its title page."""
        m = meta(gutter_mm=22.0, pad_pages=3, pad_text="This page intentionally left blank.", volume={"n": 2, "of": 3, "label": "Book 4–6"})
        us = [unit("4.1", 30, 30, book_start=True), unit("4.2", 30, 30)]
        pages, r = self.compile({"meta": m, "units": us})
        self.assertEqual((round(float(r.pages[0].mediabox.width), 1), round(float(r.pages[0].mediabox.height), 1)), (396.0, 612.0))
        self.assertIn("Volume 2 of 3", pages[0]); self.assertIn("Book 4–6", pages[0])
        self.assertEqual([p.strip() for p in pages[-3:]], ["This page intentionally left blank."] * 3)   # the three padding pages at the end say so
        text_pages = [i for i, p in enumerate(pages) if "alpha beta" in p]
        recto = next(i for i in text_pages if i % 2 == 0)                                       # page numbers are 1-based: index even = recto
        xs = []
        r.pages[recto].extract_text(visitor_text=lambda t, cm, tm, fd, fs: xs.append(tm[4] * cm[0] + cm[4]) if "alpha" in t else None)
        self.assertAlmostEqual(min(xs), 22.0 * 72 / 25.4, delta=0.6)                           # the translation's text starts at the gutter: no punctuation hangs into it

    def test_a_long_row_of_dots_wraps_inside_the_text_block(self):
        """The tokens markup makes of an editor's lacuna row (a zero-width space before each dot after the first)
        wrap like words: no dot is set past the text block's inside edge."""
        u = unit("1.1", 0, 0, book_start=True)
        u["src"] = ["."] + ["\u200b."] * 200 + GREEK[:3]; u["tgt"] = ENGLISH[:5]
        pages, r = self.compile({"meta": meta(), "units": [u]})
        pw = float(r.pages[0].mediabox.width); gutter = 16 * 72 / 25.4            # the test meta names no gutter: the template's 16 mm
        for page in r.pages:
            items = []
            page.extract_text(visitor_text=lambda t, cm, tm, fd, fs: items.append(tm[4] * cm[0] + cm[4]) if t.strip() == "." else None)
            for x in items:
                self.assertLessEqual(x, pw - gutter + 1.5, x)                                   # a dot on a verso ends before the gutter (justification places the last run within half a millimetre)
                self.assertGreaterEqual(x, gutter - 3, x)                                       # and on a recto starts after it (a run's leading space, 2.6 pt, counts from before the dot)
        self.assertGreater(sum(p.count(".") for p in pages), 150)

    def test_the_cover_is_one_page_of_back_spine_and_front(self):
        """typst/cover.typ on build.cover_data: the page is two trims plus the spine and the bleed; spine
        text appears only when the printer allows it and 7.5 pt type fits the spine at that size."""
        from sv_pdl.localpdf import build, printrules
        def cover(pages):
            d = tempfile.mkdtemp()
            try:
                document.write_cover(d, build.cover_data(meta(), pages))
                render.compile(d, timeout=120, main="cover.typ", out="cover.pdf")
                r = PdfReader(os.path.join(d, "cover.pdf"))
                return r.pages[0].extract_text(), (float(r.pages[0].mediabox.width) / 72, float(r.pages[0].mediabox.height) / 72), len(r.pages)
            finally:
                shutil.rmtree(d)
        text, size, n = cover(400)
        self.assertEqual(n, 1)
        self.assertAlmostEqual(size[0], printrules.cover_size_in("half-letter", 400)[0], places=2); self.assertAlmostEqual(size[1], 8.75, places=2)
        self.assertIn("On Nothing", text); self.assertIn("NOBODY", text); self.assertIn("Greek text with English translation", text)
        self.assertIn("Quality, as judged by nobody", text)                                     # the back cover carries the quality record
        self.assertEqual(text.count("Nobody · On Nothing"), 1)                                  # the spine: 400 pages are thick enough
        text, size, n = cover(90)
        self.assertEqual(text.count("Nobody · On Nothing"), 0)                                 # 90 pages: allowed, but 7.5 pt type does not fit the spine; never set smaller
        self.assertAlmostEqual(size[0], printrules.cover_size_in("half-letter", 90)[0], places=2)

    def test_front_matter_parity_and_facing_pages(self):
        pages, r = self.compile({"meta": meta(), "units": [unit("1.1", 40, 60, book_start=True), unit("1.2", 30, 45), unit("2.1", 20, 20, book_start=True)]})
        self.assertIn("NOBODY", pages[0])                      # page 1: the title page, a recto
        self.assertIn("Generated from the local Scaife Viewer", pages[1])
        self.assertIn("About this translation", pages[2])
        self.assertIn("Contents", pages[3])
        self.assertEqual(pages[4].strip(), "")                  # page 5 is left blank so the text opens on page 6, a verso
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        self.assertEqual((first + 1) % 2, 0)                    # the text opens on an even page
        self.assertIn("alpha", pages[first + 1])               # its translation faces it
        self.assertIn("Book 1", pages[first])
        self.assertIn("Book 1", pages[first + 1])
        self.assertIn("1.1", pages[first])
        self.assertIn("1.2", pages[first + 1])
        second_book = next(i for i, p in enumerate(pages) if "Book 2" in p and i > first)
        self.assertEqual((second_book + 1) % 2, 0)              # a book opens a fresh spread
        self.assertEqual(len(pages) % 2, 1)                     # a last recto closes the book: an odd page count
        self.assertEqual(r.metadata.title, "Nobody, On Nothing (perseus-grc1 with kit-eng1)")

    def test_a_passage_longer_than_a_page_is_split_and_parity_holds(self):
        pages, _ = self.compile({"meta": meta(), "units": [unit("1.1", 30, 1600, book_start=True), unit("1.2", 10, 10)]})
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        text_pages = pages[first:]
        self.assertGreaterEqual(len(text_pages), 6)             # 1,600 English words take at least three rectos
        for i, p in enumerate(text_pages):
            if i % 2 == 0:
                self.assertIn("NOBODY", p)                      # versos carry the author's running head
            else:
                self.assertIn("BOOK 1", p)                      # rectos the reference range
        self.assertIn("1.2", text_pages[-1])                    # the next passage realigns after the split

    def test_a_passage_of_many_pages_is_set_whole_in_bounded_time(self):
        """A work that is one division of tens of thousands of words (an ancient commentary cited
        as a whole) is set to its last word, on as many spreads as it needs: the template fits a
        passage to a page by measuring prefixes grown from a page's worth of words, never the
        whole remainder for every spread (that grew faster than the square of the length: one
        division of 50,000 words took 41 minutes), and no cap on the spreads cuts the text."""
        n = 40000                                                 # about 85 spreads: the invented words are short, some 470 a page
        t0 = time.time()
        pages, _ = self.compile({"meta": meta(), "units": [unit("1", n, n, book_start=True)]})
        secs = time.time() - t0
        text = "\n".join(pages)
        self.assertEqual(text.count("κάππα"), n // 10)              # every source word set (the words repeat in tens)
        self.assertEqual(text.count("kappa"), n // 10)              # and every translation word
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        self.assertEqual(len(pages[first:]) % 2, 0)                 # whole spreads: parity holds to the end
        self.assertGreater(len(pages[first:]), 128)                 # more spreads than the 64 that once ended a passage
        self.assertLess(secs, 90, f"a passage of {n} words a side took {secs:.0f} s")

    def test_a_heading_taller_than_a_page_never_shifts_the_pairing(self):
        """A heading no page can hold (a paragraph a translation marked as a heading) overflows its page;
        the next source page is still a verso, so the rest of the book keeps the source on the left and
        the translation facing it."""
        tall = " ".join(["heading"] * 700)
        pages, _ = self.compile({"meta": meta(), "units": [unit("1.1", 20, 20, book_start=True), unit("1.2", 30, 30, heads_tgt=[tall]), unit("1.3", 30, 30), unit("1.4", 30, 30)]})
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        self.assertEqual(first % 2, 1)                                     # the text opens on an even page (index odd)
        for i in range(first, len(pages)):
            if "ἄλφα" in pages[i]: self.assertEqual(i % 2, 1, f"Greek on page {i + 1}")        # every source page even
            if "alpha" in pages[i]: self.assertEqual(i % 2, 0, f"English on page {i + 1}")     # every translation page odd
        self.assertIn("1.4", "\n".join(pages[first:]))

    def test_a_missing_side_and_heads(self):
        pages, _ = self.compile({"meta": meta(), "units": [unit("1.1", 20, 0, heads_src=["Περὶ τῶν πρώτων"], heads_tgt=["On the first things"], book_start=True)]})
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        self.assertIn("Περὶ τῶν πρώτων", pages[first])
        self.assertIn("On the first things", pages[first + 1])
        self.assertIn("—", pages[first + 1])
        # nothing owed (the passage is struck out whole, or has no words): the facing side is blank, no dash
        pages, _ = self.compile({"meta": meta(), "units": [unit("1.1", 20, 0, book_start=True) | {"tgt": [markup.NONE_MARK]}]})
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        self.assertNotIn("—", pages[first + 1])
        self.assertIn("1.1", pages[first + 1])                                             # the number is still set

    def test_arabic_is_set_and_a_single_text_flows(self):
        pages, _ = self.compile({"meta": meta(src_lang="ara", src_lang_name="Arabic"), "units": [unit("1.1", 0, 30, book_start=True) | {"src": "في فضل علم التاريخ وتحقيق".split() * 6}]})
        first = next(i for i, p in enumerate(pages) if "alpha" in p) - 1
        self.assertIn("التاريخ", pages[first])
        pages, _ = self.compile({"meta": meta(bilingual=False, tgt_lang="", tgt_label=""), "units": [unit("1.1", 400, 0, book_start=True), unit("1.2", 400, 0)]})
        self.assertGreaterEqual(len(pages), 5)
        self.assertIn("1.2", "".join(pages))

    def test_the_translations_notes_are_footnotes_on_its_page(self):
        note = "Uncertain passage: possible omission at «kappa» (flagged by 2 of 3 reviewers). See QUALITY_REPORT.md."
        units = []
        for i in range(1, 41):
            u = unit(f"1.{i}", 40, 60, book_start=(i == 1))
            u["tgt"][-1] += markup.NOTE_MARK + "0" + markup.NOTE_MARK
            u["notes_src"], u["notes_tgt"] = [], [note]
            units.append(u)
        units.append(unit("1.41", 30, 1600) | {"notes_src": [], "notes_tgt": [note, note]})   # a passage split over spreads
        units[-1]["tgt"][5] += markup.NOTE_MARK + "0" + markup.NOTE_MARK
        units[-1]["tgt"][-1] += markup.NOTE_MARK + "1" + markup.NOTE_MARK
        pages, _ = self.compile({"meta": meta(), "units": units})
        first = next(i for i, p in enumerate(pages) if "ἄλφα" in p)
        text = pages[first:]
        self.assertEqual(sum(p.count("Uncertain passage") for p in text), 42)     # every note set once
        for i, p in enumerate(text):
            if i % 2 == 0:
                self.assertNotIn("Uncertain passage", p)                            # never on the source's page
            elif "Uncertain passage" in p:
                self.assertRegex(p, r"1\s1\.\d+\sUncertain passage")               # numbered afresh on each page, the passage named
        self.assertEqual(len(text) % 2, 0)


class NoteRuleTests(SimpleTestCase):
    def test_level_labels_come_from_the_scheme_or_the_divisions(self):
        text = types.SimpleNamespace(metadata=types.SimpleNamespace(citation=[types.SimpleNamespace(name="chapter")]))
        self.assertEqual(document.labels_for(text, 1, {"subtypes": ["book", "chapter"]}), ["chapter"])
        self.assertEqual(document.labels_for(text, 2, {"subtypes": ["book", "chapter"]}), ["book", "chapter"])   # deeper than declared: the divisions name the levels
        self.assertEqual(document.labels_for(text, 2, {"subtypes": []}), ["part", "part"])

    def test_which_notes_become_footnotes(self):
        M = markup.NOTE_MARK
        words = [f"{M}0{M}", "alpha", f"beta{M}1{M},", "gamma", f"delta{M}2{M}{M}3{M}"]
        notes = ["first", "x" * 1001, "third", "fourth"]
        w, kept, out = document.footnotes(words, notes)
        self.assertEqual(kept, ["first", "third", "fourth"])                        # a note over 1,000 characters is left out
        self.assertEqual(out, 1)
        self.assertEqual(w, [f"{M}0{M}", "alpha", "beta,", "gamma", f"delta{M}1{M}{M}2{M}"])   # its mark removed, the rest renumbered
        w, kept, out = document.footnotes(["a" + f"{M}0{M}", "b" + f"{M}1{M}", "c" + f"{M}2{M}"], ["y" * 900, "z" * 900, "w" * 900])
        self.assertEqual((len(kept), out, w), (2, 1, ["a" + f"{M}0{M}", "b" + f"{M}1{M}", "c"]))   # and so is what passes 2,500 in one passage
        self.assertEqual(document.no_notes(words, notes), (["alpha", "beta,", "gamma", "delta"], [], 4, False))   # the source side keeps none
        # a passage with no word outside its notes: the encoder wrapped the text in note tags (Parts of Animals 4.12), so the notes are the text
        wrapped = [f"{M}0{M}", f"{M}1{M}"], ["Οἱ δὲ ὄρνιθες", "τοῖς μορίοις διαφέρουσι"]
        self.assertEqual(document.no_notes(*wrapped, facing=["The", "birds"]), (["Οἱ", "δὲ", "ὄρνιθες", "τοῖς", "μορίοις", "διαφέρουσι"], [], 0, True))   # the translation has words: text in note tags
        self.assertEqual(document.no_notes(*wrapped), ([], [], 2, False))                            # none facing (a table as images, its collation in notes): apparatus, left out
        self.assertEqual(document.no_notes(*wrapped, facing=[]), ([], [], 2, False))
        self.assertEqual(document.no_notes(*wrapped, facing=["The"]), ([], [], 2, False))             # one word facing six: a heading set as a paragraph, not a translation of the notes
        self.assertEqual(document.no_notes(*wrapped, facing=["The", "birds"])[3], True)              # two facing six: a third, enough
        self.assertEqual(document.no_notes([f"{M}0{M}"], [""], facing=["a"]), ([], [], 1, False))     # an empty note is no text
        self.assertEqual(document.no_notes([], []), ([], [], 0, False))
