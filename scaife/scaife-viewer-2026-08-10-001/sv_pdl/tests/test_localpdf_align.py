"""Which passages face which (sv_pdl/localpdf/align.py): the shared citation depth and the
ordered units, over invented references, no resolver."""
from types import SimpleNamespace

from django.test import SimpleTestCase

from sv_pdl.localpdf import align


def text(names):
    citation = SimpleNamespace()
    citation.__iter__ = lambda self: iter([SimpleNamespace(name=n) for n in names])
    return SimpleNamespace(metadata=SimpleNamespace(citation=[SimpleNamespace(name=n) for n in names]))


class AlignTests(SimpleTestCase):
    def test_shared_depth_is_the_shallower_scheme(self):
        self.assertEqual(align.shared_depth(text(["book", "chapter", "section"]), text(["book", "chapter"])), 2)
        self.assertEqual(align.shared_depth(text(["book", "line"]), text(["book", "line"])), 2)
        self.assertEqual(align.citation_names(text(["book", None, "section"])), ["book", "", "section"])

    def test_units_in_the_left_order_with_leaves_grouped(self):
        left = ["1.1.1", "1.1.2", "1.2.1", "2.1.1"]
        right = ["1.1", "1.2", "2.1"]
        us = align.units(left, right, 2)
        self.assertEqual([u.ref for u in us], ["1.1", "1.2", "2.1"])
        self.assertEqual(us[0].left, ["1.1.1", "1.1.2"])
        self.assertEqual(us[0].right, ["1.1"])
        self.assertEqual([u.book_start for u in us], [True, False, True])
        self.assertEqual(us[2].path, ["2", "1"])

    def test_a_unit_missing_on_one_side_is_kept_empty_and_a_right_only_unit_follows_its_predecessor(self):
        us = align.units(["1.1", "1.3", "1.4"], ["1.1", "1.2", "1.4", "1.5"], 2)
        self.assertEqual([u.ref for u in us], ["1.1", "1.2", "1.3", "1.4", "1.5"])
        self.assertEqual(us[1].left, [])
        self.assertEqual(us[1].right, ["1.2"])
        self.assertEqual(us[2].right, [])
        self.assertEqual(us[4].left, [])

    def test_covered_passages_join_the_unit_of_the_passage_that_covers_them(self):
        us = align.units(["35", "36", "37", "38", "39", "40"], ["35", "38", "40"], 1)
        covers = {"35": ["35", "36", "37"]}                       # 38 covers nothing: 39 stays a dash
        folded, n = align.fold_covered(us, covers, 1)
        self.assertEqual(n, 2)
        self.assertEqual([(u.ref, u.left, u.right) for u in folded],
                         [("35–37", ["35", "36", "37"], ["35"]), ("38", ["38"], ["38"]), ("39", ["39"], []), ("40", ["40"], ["40"])])
        self.assertEqual(folded[0].path, ["35"])
        self.assertEqual([u.folded for u in folded], [True, False, False, False])   # the folded unit sets one line per leaf
        # deeper on the left: the covered leaf references are matched at the shared depth
        us = align.units(["1.1.1", "1.1.2", "1.2.1", "1.3.1"], ["1.1", "1.3"], 2)
        folded, n = align.fold_covered(us, {"1.1": ["1.1.1", "1.1.2", "1.2.1"]}, 2)
        self.assertEqual((n, folded[0].ref, folded[0].left), (1, "1.1–1.2", ["1.1.1", "1.1.2", "1.2.1"]))
        # a unit with a right side of its own, or a book start, is never folded; a gap ends the run
        us = align.units(["1", "2", "3"], ["1", "2"], 1)
        folded, n = align.fold_covered(us, {"1": ["1", "2", "3"]}, 1)
        self.assertEqual((n, [u.ref for u in folded]), (0, ["1", "2", "3"]))

    def test_a_declared_leaf_the_rendering_has_only_divisions_under_is_replaced_by_them(self):
        rendered = {"1.1": {}, "1.2": {}, "2.1": {}, "3": {}, "4.1.1": {}}
        refs, replaced = align.descend(["1", "2", "3", "4"], rendered)
        self.assertEqual((refs, replaced), (["1.1", "1.2", "2.1", "3", "4.1.1"], ["1", "2", "4"]))   # document order; 3 is a passage itself
        self.assertEqual(align.descend(["5"], rendered), (["5"], []))                              # nothing under a reference the rendering lacks: kept for the dash
        self.assertEqual(align.descend(["1.1", "1.2"], rendered), (["1.1", "1.2"], []))          # a scheme as deep as the text: unchanged
        self.assertEqual((align.deepest(refs), align.deepest([])), (3, 0))

    def test_a_numbered_division_the_scheme_does_not_cite_is_dropped_from_the_rendered_keys(self):
        rendered = {"1": {"w": 0}, "1.I": {"w": 1}, "1.II": {"w": 2}, "1.III": {"w": 3}}
        short, k = align.rekey_uncited(rendered, ["I", "II", "III"])
        self.assertEqual((list(short), k), (["I", "II", "III"], 1)); self.assertEqual(short["II"], {"w": 2})   # order kept; the chapter's own key goes
        self.assertEqual(align.rekey_uncited(rendered, ["1.I", "1.II"]), (rendered, 0))                       # a scheme that cites the chapter: as given
        self.assertEqual(align.rekey_uncited(rendered, ["I", "IV"]), (rendered, 0))                           # not every reference found so: as given
        self.assertEqual(align.rekey_uncited({"a.b.1": {}, "a.b.2": {}}, ["1", "2"]), ({"1": {}, "2": {}}, 2))
        books = {"1.1": {}, "1.2": {}, "2.1": {}, "2.2": {}}                                                   # a scheme declared shallower than its text (De morbis: the
        self.assertEqual(align.rekey_uncited(books, ["1", "2"]), (books, 0))                                  # books hold the chapters): 1.1 and 2.1 would collide; descend's case
        self.assertEqual(align.rekey_uncited({}, ["1"]), ({}, 0)); self.assertEqual(align.rekey_uncited(rendered, []), (rendered, 0))

    def test_a_declared_leaf_the_rendering_has_no_passage_of_folds_up_to_its_division(self):
        rendered = {"1": {}, "2": {}, "3.1": {}}
        refs, folded = align.ascend(["1.1", "1.2", "2.1", "3.1", "4.1"], rendered)
        self.assertEqual((refs, folded), (["1", "2", "3.1", "4.1"], ["1.1", "1.2", "2.1"]))   # a run folds once; a rendered leaf stays; no passage above: kept for the dash
        self.assertEqual(align.ascend(["1", "2", "3"], {"": {}}), ([""], ["1", "2", "3"]))      # one unreferenced passage takes every leaf
        self.assertEqual(align.ascend(["1", "2"], {"1": {}, "2": {}}), (["1", "2"], []))

    def test_the_schemes_references_are_extended_with_what_the_rendering_cites(self):
        rendered = {"8.1": {}, "8.2": {}, "8.3": {}, "9.1": {}, "9": {}, "1.2.3": {}, "40.1": {}}
        refs, n = align.extend_refs(["8.1", "9.1"], rendered, 2, ["8", "9"])
        self.assertEqual((refs, n), (["8.1", "8.2", "8.3", "9.1", "9"], ["8.2", "8.3", "9"]))   # document order; not deeper than the scheme; not a division it has not
        self.assertEqual(align.extend_refs(["8.1", "7.1"], rendered, 2, ["7", "8"]), (["8.1", "7.1"], []))   # the rendering lacks 7.1: the scheme alone
        self.assertEqual(align.extend_refs(["8.1", "8.2", "8.3"], rendered, 2, ["8"]), (["8.1", "8.2", "8.3"], []))

    def test_a_right_only_unit_opening_a_division_goes_before_that_divisions_units(self):
        us = align.units(["8.1", "8.2", "9.1", "9.2"], ["8.1", "8", "9"], 2)
        self.assertEqual([u.ref for u in us], ["8.1", "8", "8.2", "9", "9.1", "9.2"])
        self.assertEqual([u.book_start for u in us], [True, False, False, True, False, False])

    def test_a_passage_cited_above_the_leaf_level_faces_the_units_under_it(self):
        us = align.units(["8.1", "8.2", "8.3", "9.1", "9.2", "10.1"], ["8.1", "8", "9", "10.1"], 2)
        folded, n = align.fold_shallow(us, 2)
        self.assertEqual(n, 4)
        self.assertEqual([(u.ref, u.left, u.right, u.folded) for u in folded],
                         [("8.1", ["8.1"], ["8.1"], False), ("8.2–8.3", ["8.2", "8.3"], ["8"], True),
                          ("9.1–9.2", ["9.1", "9.2"], ["9"], True), ("10.1", ["10.1"], ["10.1"], False)])
        self.assertEqual(folded[2].path, ["9"])
        # a shared unit, or one of another division, is never folded; the Greek side may be the shallow one too
        us = align.units(["8", "9.1"], ["8.1", "8.2", "9.1"], 2)
        folded, n = align.fold_shallow(us, 2)
        self.assertEqual((n, [(u.ref, u.left, u.right) for u in folded]), (2, [("8.1–8.2", ["8"], ["8.1", "8.2"]), ("9.1", ["9.1"], ["9.1"])]))
        self.assertEqual(align.fold_shallow(align.units(["1", "2"], ["1", "2"], 1), 1)[1], 0)

    def test_a_division_only_one_edition_has_is_left_out_and_reported(self):
        left = ["1.1.1", "1.2.1", "2.1.1", "3.1.1"]            # a volume with books 1-3
        right = ["2.1", "2.2", "3.1", "4.1", "11.1"]           # a translation of books 2-4 and 11
        us, dropped = align.units_and_dropped(left, right, 2)
        self.assertEqual([u.ref for u in us], ["2.1", "2.2", "3.1"])
        self.assertEqual(us[1].left, [])                       # a unit missing inside a shared book stays, with a dash
        self.assertEqual(dropped, {"left": ["1"], "right": ["4", "11"]})
        self.assertEqual(align.units(left, right, 2), us)
        self.assertEqual(align.units_and_dropped(["1", "3"], ["2", "3"], 1)[1], {"left": [], "right": []})   # one level: one division

    def test_a_single_level_scheme_opens_no_divisions_beyond_the_first(self):
        us = align.units(["1", "2", "3"], ["1", "2", "3"], 1)
        self.assertEqual([u.book_start for u in us], [True, True, True])   # the template ignores book_start when there is one level
        self.assertEqual(align.group(["1", "2"], 1), {"1": ["1"], "2": ["2"]})
