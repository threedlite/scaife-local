"""Host-side tests for scripts/build-oga-corpora.py on invented corpora.

Run from the repo root:  python3 -m unittest scripts/test_build_oga_corpora.py
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("build_oga_corpora", os.path.join(HERE, "build-oga-corpora.py"))
boc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boc)

WORK = """<?xml version="1.0" encoding="UTF-8"?>
<ti:work xmlns:ti="http://chs.harvard.edu/xmlns/cts" groupUrn="urn:cts:greekLit:xx0001" urn="urn:cts:greekLit:xx0001.xx001" xml:lang="grc">
  <ti:title xml:lang="eng">Invented</ti:title>
  <ti:edition urn="urn:cts:greekLit:xx0001.xx001.test-grc1" workUrn="urn:cts:greekLit:xx0001.xx001" xml:lang="grc">
    <ti:label xml:lang="eng">Invented</ti:label>
  </ti:edition>
{extra}</ti:work>
"""
KIT_ENTRY = """  <ti:translation urn="urn:cts:greekLit:xx0001.xx001.kit-eng1{suffix}" workUrn="urn:cts:greekLit:xx0001.xx001" xml:lang="eng">
    <ti:label xml:lang="eng">Invented, English</ti:label>
    <ti:description xml:lang="eng">Machine translation.</ti:description>
  </ti:translation>
"""


def with_cts_prefix(xml):
    """The same catalogue text with the `cts:` prefix, declared and used (as some Perseus works do)."""
    return xml.replace("<ti:", "<cts:").replace("</ti:", "</cts:").replace("xmlns:ti=", "xmlns:cts=")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.oga = os.path.join(self.tmp, "oga")
        self.clones = os.path.join(self.tmp, "clones")
        self.out = os.path.join(self.tmp, "out")
        # snapshot: one greekLit work with its edition; no First1K or PTA snapshot
        snap = os.path.join(self.oga, "canonical-greekLit-0.0.1", "data", "xx0001", "xx001")
        write(os.path.join(snap, "__cts__.xml"), WORK.format(extra=""))
        write(os.path.join(snap, "xx0001.xx001.test-grc1.xml"), "<TEI>snapshot text</TEI>")
        write(os.path.join(self.oga, "canonical-greekLit-0.0.1", "README.md"), "the snapshot's readme")
        write(os.path.join(self.oga, "canonical-greekLit-0.0.1", "license.md"), "CC BY-SA 4.0 text")
        write(os.path.join(self.oga, "canonical-greekLit-0.0.1", "build.xml"), "not a notice, not under data")
        # live clone: the same work with a newer edition text, two kit translations, and a work
        # the snapshot lacks with a kit translation of its own
        live = os.path.join(self.clones, "canonical-greekLit", "data", "xx0001", "xx001")
        write(os.path.join(live, "__cts__.xml"),
              WORK.format(extra=KIT_ENTRY.format(suffix="") + KIT_ENTRY.format(suffix="-high")))
        write(os.path.join(live, "xx0001.xx001.test-grc1.xml"), "<TEI>live text, newer</TEI>")
        write(os.path.join(live, "xx0001.xx001.kit-eng1.xml"), "<TEI>english</TEI>")
        write(os.path.join(live, "xx0001.xx001.kit-eng1-high.xml"), "<TEI>english high</TEI>")
        other = os.path.join(self.clones, "canonical-greekLit", "data", "xx0002", "xx001")
        write(os.path.join(other, "__cts__.xml"), WORK.format(extra=KIT_ENTRY.format(suffix="")).replace("xx0001", "xx0002"))
        write(os.path.join(other, "xx0002.xx001.kit-eng1.xml"), "<TEI>english</TEI>")
        os.makedirs(os.path.join(self.clones, "canonical-latinLit", "data"))
        os.makedirs(os.path.join(self.clones, "kit-texts", "data"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_snapshot_served_with_kit_translations_overlaid(self):
        rep = boc.build(self.oga, self.clones, self.out, translations="clones")
        g = rep["corpora"]["canonical-greekLit"]
        self.assertEqual(g["snapshot"], "canonical-greekLit-0.0.1")
        self.assertEqual((g["files"], g["overlaid"], g["skipped"], g["works_merged"]), (2, 2, 1, 1))
        work = os.path.join(self.out, "canonical-greekLit", "data", "xx0001", "xx001")
        with open(os.path.join(work, "xx0001.xx001.test-grc1.xml")) as fh:
            self.assertEqual(fh.read(), "<TEI>snapshot text</TEI>")          # the snapshot's text, not the clone's
        self.assertTrue(os.path.isfile(os.path.join(work, "xx0001.xx001.kit-eng1-high.xml")))
        with open(os.path.join(work, "__cts__.xml")) as fh:
            cts = fh.read()
        self.assertEqual(cts.count("<ti:translation"), 2)
        self.assertIn("kit-eng1-high", cts)
        self.assertTrue(cts.rstrip().endswith("</ti:work>"))
        # the snapshot's own __cts__.xml is untouched (a copy was merged, not a link)
        with open(os.path.join(self.oga, "canonical-greekLit-0.0.1", "data", "xx0001", "xx001", "__cts__.xml")) as fh:
            self.assertNotIn("kit-", fh.read())
        self.assertFalse(os.path.exists(os.path.join(self.out, "canonical-greekLit", "data", "xx0002")))   # work not in the snapshot
        self.assertFalse(os.path.exists(os.path.join(self.out, "canonical-greekLit", "build.xml")))        # only data/ and the notices travel
        with open(os.path.join(self.out, "canonical-greekLit", ".snapshot")) as fh:
            self.assertEqual(fh.read().strip(), "canonical-greekLit-0.0.1")

    def test_passthrough_links_and_absent_snapshots(self):
        rep = boc.build(self.oga, self.clones, self.out, translations="clones")
        self.assertTrue(os.path.islink(os.path.join(self.out, "canonical-latinLit")))
        self.assertTrue(os.path.islink(os.path.join(self.out, "kit-texts")))
        link = os.readlink(os.path.join(self.out, "canonical-latinLit"))
        self.assertFalse(os.path.isabs(link), link)                                          # relative: the set points at its clones wherever the tree is put
        self.assertTrue(os.path.isdir(os.path.join(self.out, "canonical-latinLit", "data")))
        self.assertEqual(rep["corpora"]["canonical-latinLit"]["link"], link)
        self.assertFalse(os.path.lexists(os.path.join(self.out, "canonical-pdlrefwk")))     # not in the clones: no link
        self.assertIsNone(rep["corpora"]["First1KGreek"]["snapshot"])
        self.assertFalse(os.path.exists(os.path.join(self.out, "First1KGreek")))
        with open(os.path.join(self.out, boc.MARKER)) as fh:
            self.assertEqual(json.load(fh)["set"], "oga")

    def test_relink_points_an_older_sets_absolute_links_at_the_clones_relative_and_touches_nothing_else(self):
        boc.build(self.oga, self.clones, self.out, translations="none")
        for name in ("canonical-latinLit", "kit-texts"):                                     # as a set built before this rule has them
            p = os.path.join(self.out, name); os.unlink(p); os.symlink(os.path.abspath(os.path.join(self.clones, name)), p)
        greek = os.path.join(self.out, "canonical-greekLit"); before = sorted(os.listdir(greek))
        links = boc.relink(self.clones, self.out)
        self.assertEqual(set(links), {"canonical-latinLit", "kit-texts"})
        for name, link in links.items():
            self.assertFalse(os.path.isabs(link)); self.assertEqual(os.readlink(os.path.join(self.out, name)), link)
            self.assertTrue(os.path.isdir(os.path.join(self.out, name, "data")))
        self.assertEqual(sorted(os.listdir(greek)), before)
        with open(os.path.join(self.out, boc.MARKER)) as fh:
            self.assertEqual(json.load(fh)["corpora"]["kit-texts"]["link"], links["kit-texts"])
        with self.assertRaises(SystemExit):                                                 # not a set of this script: refused
            boc.relink(self.clones, os.path.join(self.tmp, "nowhere"))

    def test_rebuild_replaces_only_its_own_output_and_never_the_kits_exports(self):
        boc.build(self.oga, self.clones, self.out, translations="clones")
        with self.assertRaises(SystemExit):                      # an existing set needs --replace
            boc.build(self.oga, self.clones, self.out, translations="clones")
        boc.build(self.oga, self.clones, self.out, translations="clones", replace=True)   # overlaid files are not the kit's own
        foreign = os.path.join(self.tmp, "foreign")
        os.makedirs(foreign)
        write(os.path.join(foreign, "keep.txt"), "x")
        with self.assertRaises(SystemExit):
            boc.build(self.oga, self.clones, foreign, replace=True)
        self.assertTrue(os.path.exists(os.path.join(foreign, "keep.txt")))
        # the kit exported a translation into the set: a rebuild is refused and the file survives
        boc.build(self.oga, self.clones, self.out, translations="none", replace=True)
        own = os.path.join(self.out, "canonical-greekLit", "data", "xx0001", "xx001", "xx0001.xx001.kit-eng1.xml")
        write(own, "<TEI>made from the snapshot</TEI>")
        with self.assertRaises(SystemExit):
            boc.build(self.oga, self.clones, self.out, translations="none", replace=True)
        self.assertTrue(os.path.exists(own))
        self.assertEqual(boc.kit_files_not_overlaid(self.out), ["canonical-greekLit/data/xx0001/xx001/xx0001.xx001.kit-eng1.xml"])

    def test_translations_none_and_from_a_directory(self):
        rep = boc.build(self.oga, self.clones, self.out, translations="none")
        self.assertEqual(rep["translations"], "none")
        work = os.path.join(self.out, "canonical-greekLit", "data", "xx0001", "xx001")
        self.assertFalse(os.path.exists(os.path.join(work, "xx0001.xx001.kit-eng1.xml")))
        with open(os.path.join(work, "__cts__.xml")) as fh:
            self.assertNotIn("kit-", fh.read())
        self.assertEqual(rep["corpora"]["canonical-greekLit"]["overlaid"], 0)
        # a separate export root shaped like data-sources: only its translations are overlaid
        root = os.path.join(self.tmp, "oga-kit")
        w = os.path.join(root, "canonical-greekLit", "data", "xx0001", "xx001")
        write(os.path.join(w, "__cts__.xml"), WORK.format(extra=KIT_ENTRY.format(suffix="-oga")))
        write(os.path.join(w, "xx0001.xx001.kit-eng1-oga.xml"), "<TEI>english from the snapshot</TEI>")
        rep = boc.build(self.oga, self.clones, self.out, translations=root, replace=True)
        self.assertEqual(rep["translations"], root)
        self.assertTrue(os.path.isfile(os.path.join(work, "xx0001.xx001.kit-eng1-oga.xml")))
        self.assertFalse(os.path.exists(os.path.join(work, "xx0001.xx001.kit-eng1-high.xml")))
        with open(os.path.join(work, "__cts__.xml")) as fh:
            cts = fh.read()
        self.assertEqual(cts.count("<ti:translation"), 1)
        self.assertIn("kit-eng1-oga", cts)

    def test_cts_prefix_is_matched_not_assumed_and_overlays_are_copies(self):
        # a clone whose catalogue file uses the `cts:` prefix (some Perseus works): its entries are found and re-prefixed
        live = os.path.join(self.clones, "canonical-greekLit", "data", "xx0001", "xx001")
        write(os.path.join(live, "__cts__.xml"), with_cts_prefix(WORK.format(extra=KIT_ENTRY.format(suffix="") + KIT_ENTRY.format(suffix="-high"))))
        rep = boc.build(self.oga, self.clones, self.out, translations="clones", replace=True)
        self.assertEqual(rep["corpora"]["canonical-greekLit"]["overlaid"], 2)
        work = os.path.join(self.out, "canonical-greekLit", "data", "xx0001", "xx001")
        with open(os.path.join(work, "__cts__.xml")) as fh:
            cts = fh.read()
        self.assertEqual(cts.count("<ti:translation"), 2); self.assertNotIn("<cts:", cts); self.assertNotIn("</cts:", cts)   # URNs still say urn:cts:
        import xml.etree.ElementTree as ET; ET.fromstring(cts.encode())
        # overlaid kit files are copies, not links to the clone's served files; the snapshot's texts are links
        src = os.path.join(live, "xx0001.xx001.kit-eng1.xml"); dst = os.path.join(work, "xx0001.xx001.kit-eng1.xml")
        self.assertNotEqual(os.stat(src).st_ino, os.stat(dst).st_ino)
        self.assertEqual(os.stat(os.path.join(work, "xx0001.xx001.test-grc1.xml")).st_ino,
                         os.stat(os.path.join(self.oga, "canonical-greekLit-0.0.1", "data", "xx0001", "xx001", "xx0001.xx001.test-grc1.xml")).st_ino)
        # a snapshot catalogue with a `cts:` prefix takes `ti:` entries re-prefixed
        merged = boc.merge_cts(with_cts_prefix(WORK.format(extra="")), [KIT_ENTRY.format(suffix="")])
        self.assertEqual(merged.count("<cts:translation"), 1); self.assertNotIn("<ti:", merged); self.assertNotIn("</ti:", merged); ET.fromstring(merged.encode())

    def test_merge_refuses_malformed_entries(self):
        with self.assertRaises(Exception):
            boc.merge_cts(WORK.format(extra=""), ["<ti:translation urn='x'>unclosed"])
        self.assertEqual(boc.merge_cts(WORK.format(extra=""), []), WORK.format(extra=""))



    def test_notices_travel_with_the_set_and_relink_adds_them_to_an_older_set(self):
        """A published set keeps each corpus's licence and readme beside its data/, and a README at its
        top says where everything came from; --relink gives both to a set built before this rule."""
        rep = boc.build(self.oga, self.clones, self.out, translations="clones")
        corpus = os.path.join(self.out, "canonical-greekLit")
        self.assertEqual(rep["corpora"]["canonical-greekLit"]["notices"], ["README.md", "license.md"])
        with open(os.path.join(corpus, "license.md")) as fh:
            self.assertEqual(fh.read(), "CC BY-SA 4.0 text")
        with open(os.path.join(self.out, "README.md")) as fh:
            readme = fh.read()
        self.assertIn("canonical-greekLit-0.0.1", readme)                 # the snapshot id
        self.assertIn(boc.OGA_DOI, readme)                                 # the deposit
        self.assertIn("`README.md`, `license.md`", readme)                 # the notices kept
        self.assertIn("not in the snapshot", readme)                       # First1K and PTA, absent here
        self.assertIn("../clones/kit-texts", readme)                       # the pass-through link, relative to the set
        self.assertIn("*.kit-*.xml", readme)                               # what was added
        # an older set: no notices, no README, and a report that does not list them
        for f in ("license.md", "README.md"):
            os.remove(os.path.join(corpus, f))
        os.remove(os.path.join(self.out, "README.md"))
        with open(os.path.join(self.out, boc.MARKER)) as fh:
            report = json.load(fh)
        report["corpora"]["canonical-greekLit"].pop("notices")
        with open(os.path.join(self.out, boc.MARKER), "w") as fh:
            json.dump(report, fh)
        boc.relink(self.clones, self.out)                                  # the report's `oga` directory is used
        self.assertTrue(os.path.isfile(os.path.join(corpus, "license.md")))
        self.assertTrue(os.path.isfile(os.path.join(self.out, "README.md")))
        with open(os.path.join(self.out, boc.MARKER)) as fh:
            self.assertEqual(json.load(fh)["corpora"]["canonical-greekLit"]["notices"], ["README.md", "license.md"])
        # the data was never touched
        with open(os.path.join(corpus, "data", "xx0001", "xx001", "xx0001.xx001.test-grc1.xml")) as fh:
            self.assertEqual(fh.read(), "<TEI>snapshot text</TEI>")


if __name__ == "__main__":
    unittest.main()
