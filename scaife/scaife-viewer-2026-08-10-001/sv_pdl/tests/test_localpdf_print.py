"""The print-on-demand rules (sv_pdl/localpdf/printrules.py): KDP's inside margin by page count, never
under the half inch every margin keeps (the print-on-demand services' common rule), the page's four
margins derived from it, the measured-margin check, the page-count limits and the blank pages that
bring a short book to the minimum, the volume plan of a long book, the cover's size and the spine."""
from django.test import SimpleTestCase

from sv_pdl.localpdf import printrules as P


def unit(ref, words, book_start=False):
    return {"ref": ref, "path": ref.split("."), "src": ["w"] * words, "tgt": ["w"] * words, "book_start": book_start}


class PrintRulesTests(SimpleTestCase):
    def test_the_inside_margin_follows_the_page_count_and_never_falls_under_the_half_inch(self):
        self.assertEqual(P.MARGIN_MIN_IN, 0.5)                                                # the rule for every side (the user, 2026-12-22)
        self.assertEqual([P.gutter_in(n) for n in (24, 150, 151, 300, 301, 500, 501, 700, 701, 828, 2000)],
                         [0.5, 0.5, 0.5, 0.5, 0.625, 0.625, 0.75, 0.75, 0.875, 0.875, 0.875])   # KDP's 0.375 band is lifted to the half inch
        self.assertEqual(P.gutter_mm(100), round(0.5 * 25.4 + 1.0, 2))                       # a millimetre over the figure
        self.assertEqual(P.gutter_mm(400), round(0.625 * 25.4 + 1.0, 2))
        self.assertEqual(P.estimate_pages(1000), P.FRONT_PAGES + 2)

    def test_the_four_margins_are_derived_from_the_half_inch_and_keep_everything_outside_it(self):
        m = P.margins_mm(100)
        self.assertEqual(m["edge"], 12.7)                                                     # the safe edge in millimetres: half an inch
        self.assertEqual(m["outside"], round(12.7 + P.NUM_COLUMN_MM + P.NUM_GAP_MM, 2))        # the passage number's column begins at the edge
        self.assertEqual(m["inside"], m["outside"])                                          # the text block is centred: the inside is as wide as the outside
        self.assertGreaterEqual(m["inside"], P.gutter_mm(100))                                 # and never under the gutter the page count needs
        self.assertEqual(m["top"], round(12.7 + P.HEAD_BOX_MM + P.HEAD_ASCENT_MM + P.GUTTER_SAFETY_MM, 2))   # the running head, raised head_ascent, ends under the edge
        self.assertGreaterEqual(m["bottom"], 12.7)
        self.assertEqual((m["num_gap"], m["head_ascent"]), (P.NUM_GAP_MM, P.HEAD_ASCENT_MM))
        for side in ("inside", "outside", "top", "bottom"):
            self.assertGreaterEqual(m[side], 12.7, side)
        self.assertEqual(P.margins_mm(400), m)                                                 # a gutter under the column's width changes nothing
        long = P.margins_mm(800)                                                               # a gutter wider than the column (0.875 in band) widens both sides alike
        self.assertEqual((long["inside"], long["outside"]), (P.gutter_mm(800), P.gutter_mm(800)))
        self.assertGreater(long["inside"], m["inside"])
        self.assertEqual({k: v for k, v in long.items() if k not in ("inside", "outside")}, {k: v for k, v in m.items() if k not in ("inside", "outside")})

    def test_a_measured_book_is_checked_on_every_side_and_a_breach_makes_it_not_printable(self):
        good = {"inside": 0.54, "outside": 0.504, "top": 0.57, "bottom": 0.66}
        self.assertEqual(P.margin_faults(good, 0.5), [])
        self.assertEqual(P.margin_faults(None, 0.5), [])                                       # not measured: nothing to say
        self.assertEqual(P.margin_faults({**good, "outside": 0.495}, 0.5), [])                 # within the measurer's tolerance
        self.assertEqual(P.margin_faults({**good, "outside": 0.276}, 0.5), ["outside 0.28 in, under 0.5 in"])
        self.assertEqual(P.margin_faults({**good, "inside": 0.54}, 0.625), ["inside 0.54 in, under 0.625 in"])   # the inside must reach the gutter
        self.assertEqual(P.margin_faults({"inside": 0.3, "outside": 0.3, "top": 0.3, "bottom": 0.3}, 0.5),
                         ["inside 0.30 in, under 0.5 in", "outside 0.30 in, under 0.5 in", "top 0.30 in, under 0.5 in", "bottom 0.30 in, under 0.5 in"])
        self.assertEqual(P.status(100, faults=["outside 0.28 in, under 0.5 in"]), "ink inside the margin (outside 0.28 in, under 0.5 in): not printable")
        self.assertEqual(P.status(100, faults=[]), "printable")
        self.assertEqual(P.SAFE_IN, P.MARGIN_MIN_IN)                                           # the cover's text keeps the same distance from the trim

    def test_a_short_book_is_padded_to_the_minimum_with_marked_pages(self):
        self.assertEqual([P.pad_pages(n) for n in (5, 13, 14, 20, 23, 24, 30)], [19, 11, 10, 4, 1, 0, 0])   # any length: the pages are marked, not blank
        self.assertEqual(P.status(24), "printable")
        self.assertEqual(P.status(24, padded=4), "printable (4 pages added, each marked as left blank)")
        self.assertEqual(P.PAD_TEXT, "This page intentionally left blank.")
        self.assertIn("not printable", P.status(12))
        self.assertEqual(P.status(900, volumes=2), "over 828 pages: printable as 2 volumes")
        self.assertIn("not printable in one volume", P.status(900))

    def test_a_long_book_is_cut_into_volumes_before_division_starts(self):
        units = [unit(f"{b}.{i}", 100, book_start=(i == 1)) for b in range(1, 5) for i in range(1, 11)]   # 4 books of 10 passages
        self.assertEqual(P.plan_volumes(units, 800, books=True), [(0, 40)])                                 # fits: one volume
        plan = P.plan_volumes(units, 1700, books=True)                                                    # 42 pages a passage: ~17 fit a volume
        self.assertEqual(plan, [(0, 10), (10, 20), (20, 30), (30, 40)])                                   # cut before each book, never inside
        self.assertEqual(P.volume_label(units[0:10], ["book", "chapter"], True), "Book 1")
        self.assertEqual(P.volume_label(units[0:20], ["book", "chapter"], True), "Books 1–2")
        self.assertEqual([P.plural(n) for n in ("book", "speech", "homily", "day", "Letters", "epistle", "index")], ["books", "speeches", "homilies", "days", "Letters", "epistles", "indexes"])
        # one division longer than a volume is split inside it, in equal shares; a work without divisions at passage boundaries
        one = [unit(f"1.{i}", 100, book_start=(i == 1)) for i in range(1, 41)]
        self.assertEqual(P.plan_volumes(one, 1700, books=True), [(0, 13), (13, 27), (27, 40)])
        self.assertEqual(P.plan_volumes(one, 1700, books=False), [(0, 13), (13, 27), (27, 40)])
        self.assertEqual(P.volume_label(one[0:13], ["section"], False), "Sections 1.1–1.13")
        # the volumes are balanced: 39 books of unequal length over three volumes, each near a third, none over the cap
        poly = [unit(f"{b}.{i}", 50 + (b % 5) * 30, book_start=(i == 1)) for b in range(1, 40) for i in range(1, 6)]
        plan = P.plan_volumes(poly, 2060, books=True)
        sizes = [sum(len(u["src"]) + len(u["tgt"]) for u in poly[a:b]) for a, b in plan]
        self.assertEqual(len(plan), 3); self.assertLess(max(sizes) - min(sizes), 0.2 * max(sizes))
        self.assertTrue(all(poly[a]["book_start"] for a, b in plan))

    def test_the_cover_is_the_trim_twice_with_the_spine_and_bleed(self):
        self.assertEqual(P.spine_in(400), 0.9008)
        self.assertEqual(P.cover_size_in("half-letter", 400), (2 * 5.5 + 0.9008 + 0.25, 8.75))
        self.assertLess(P.spine_in(P.SPINE_TEXT_MIN_PAGES), 0.2)      # a spine too thin for 7.5 pt type: the template leaves it blank
