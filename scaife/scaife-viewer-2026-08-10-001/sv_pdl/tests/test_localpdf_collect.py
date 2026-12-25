"""The hand-over set of built PDFs (sv_pdl/localpdf/collect.py): copies under readable names, the index,
the failure list and the README, on invented texts and a stub builder; the cache directory is a temporary one."""
import csv
import glob
import json
import os
import tempfile
from unittest import mock
from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from sv_pdl.localpdf import cache, collect, document


def text(urn, path, labels):
    anc = [SimpleNamespace(label=name) for name in labels]
    return SimpleNamespace(urn=urn, metadata=SimpleNamespace(path=path), label=labels[-1], ancestors=lambda: anc)


class CollectTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.cache = os.path.join(d, "cache")
        os.makedirs(self.cache)
        self.out = os.path.join(d, "out")
        files = {}
        for n in ("g1", "e1", "g2", "e2"):
            files[n] = os.path.join(d, n + ".xml")
            with open(files[n], "w") as f:
                f.write(f"<TEI>{n}</TEI>")
        self.pairs = [(text("urn:cts:greekLit:tlg0001.tlg001.test-grc1", files["g1"], ["Nobody", "On Nothing"]),
                       text("urn:cts:greekLit:tlg0001.tlg001.kit-eng1", files["e1"], ["Nobody", "On Nothing"])),
                      (text("urn:cts:greekLit:tlg0002.tlg001.test-grc1", files["g2"], ["Someone", "On Something"]),
                       text("urn:cts:greekLit:tlg0002.tlg001.kit-eng1", files["e2"], ["Someone", "On Something"]))]

    def tearDown(self):
        self.tmp.cleanup()

    def builder(self, left, right):
        if "tlg0002" in str(left.urn):
            raise RuntimeError("typst: layout did not converge")
        p = cache.paths(cache.key(left, right))["pdf"]
        with open(p, "wb") as f:
            f.write(b"%PDF-1.7 fake")
        return {"pages": 12, "units": 30, "seconds": 2.5, "bytes": 13, "left": str(left.urn), "right": str(right.urn), "builder": document.TEMPLATE_VERSION, "covers": "Books 1–3"}

    def test_a_translation_made_from_several_edition_files_gets_a_book_per_file(self):
        """A work whose source text the repository keeps in several edition files (one per range of books)
        has a translation naming each as a digital source: one book per edition, in the header's order;
        a header naming none pairs with the work's first edition."""
        eds = [SimpleNamespace(urn=f"urn:cts:greekLit:tlg0001.tlg001.test-grc{i}") for i in (1, 2, 3)]
        self.assertEqual(collect.editions_for({"source_urn": "urn:cts:greekLit:tlg0001.tlg001.test-grc2",
                                               "source_urns": ["urn:cts:greekLit:tlg0001.tlg001.test-grc2", "urn:cts:greekLit:tlg0001.tlg001.test-grc1",
                                                               "urn:cts:greekLit:tlg0001.tlg001.test-grc3"]}, eds), [eds[1], eds[0], eds[2]])
        self.assertEqual(collect.editions_for({"source_urn": "urn:cts:greekLit:tlg0001.tlg001.test-grc3", "source_urns": ["urn:cts:greekLit:tlg0001.tlg001.test-grc3"]}, eds), [eds[2]])
        self.assertEqual(collect.editions_for({"source_urn": "", "source_urns": []}, eds), [eds[0]])
        self.assertEqual(collect.editions_for({"source_urn": "urn:cts:greekLit:tlg0001.tlg001.other-grc9", "source_urns": ["urn:cts:greekLit:tlg0001.tlg001.other-grc9"]}, eds), [eds[0]])
        self.assertEqual(collect.editions_for({"source_urn": ""}, []), [])

    def test_copies_index_failures_and_readme(self):
        def hdr(path):
            return {"quality": "Quality record: 0.9 relative.", "translator": "translate_kit 1.3", "date": "2026-12-20", "source": "Teubner 1900"}
        logs, errs = [], []
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs, self.out, builder=self.builder, read_header=hdr, log=logs.append, err=errs.append, label="kit-")
        self.assertEqual(n, {"built": 1, "failed": 1, "skipped": 0, "kept": 0, "removed": 0, "deferred": 0})
        name = "tlg0001.tlg001.test-grc1+kit-eng1.pdf"
        self.assertEqual(open(os.path.join(self.out, name), "rb").read(), b"%PDF-1.7 fake")
        self.assertEqual(json.load(open(os.path.join(self.out, name[:-4] + ".json")))["pages"], 12)
        rows = list(csv.DictReader(open(os.path.join(self.out, "INDEX.csv"), encoding="utf-8")))
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["file"], rows[0]["author"], rows[0]["work"], rows[0]["pages"], rows[0]["quality"], rows[0]["covers"]),
                         (name, "Nobody", "On Nothing", "12", "Quality record: 0.9 relative.", "Books 1–3"))
        self.assertEqual(rows[0]["translation"], "urn:cts:greekLit:tlg0001.tlg001.kit-eng1")
        failed = open(os.path.join(self.out, "FAILED.txt"), encoding="utf-8").read()
        self.assertIn("tlg0002.tlg001.test-grc1 + urn:cts:greekLit:tlg0002.tlg001.kit-eng1\ttypst: layout did not converge", failed)
        readme = open(os.path.join(self.out, "README.md"), encoding="utf-8").read()
        self.assertIn("1 book file(s) built, 1 pair(s) listed in `FAILED.txt`", readme)
        self.assertIn("never a verdict", readme)
        self.assertIn("`kit-`", readme)
        self.assertEqual(len(errs), 1)
        self.assertTrue(any(name in line for line in logs))

    def test_a_stale_books_file_another_builder_removed_meanwhile_is_no_failure(self):
        """Several builders on one set reach the same stale pair in the same moment: the second finds the
        first has already removed a file. That is what it wanted; it goes on (a backlog container died
        on this on 2026-12-22, one of four)."""
        os.makedirs(self.out, exist_ok=True)
        left, right = self.pairs[0]
        base = collect.pair_files(left, right)[0]
        for ext in (".pdf", ".json", ".cover.pdf"):
            open(os.path.join(self.out, base + ext), "w").write("x")
        real = os.remove
        gone = []
        def racing(path):                      # the other builder takes the second file between the listing and the removal
            if path.endswith(".json") and not gone:
                gone.append(path); real(path)
            real(path)
        with mock.patch.object(collect.os, "remove", side_effect=racing):
            collect.remove_pair(self.out, left, right)
        self.assertEqual(glob.glob(os.path.join(self.out, base + ".*")), [])
        collect.remove_files([os.path.join(self.out, "never-there.pdf")])     # nothing to remove: nothing happens

    def test_a_book_another_builder_removes_between_two_looks_is_simply_not_up_to_date(self):
        os.makedirs(self.out, exist_ok=True)
        left, right = self.pairs[0]
        name = document.file_name(left, right, "pages")
        open(os.path.join(self.out, name), "w").write("x")
        json.dump({"builder": document.TEMPLATE_VERSION, "pages": 3}, open(os.path.join(self.out, name[:-4] + ".json"), "w"))
        self.assertTrue(collect.up_to_date(self.out, name, left, right))
        real = os.path.getmtime
        def taken(path):                       # the other builder removed the book after this one saw it
            if path.endswith(name): raise FileNotFoundError(path)
            return real(path)
        with mock.patch.object(collect.os.path, "getmtime", side_effect=taken):
            self.assertFalse(collect.up_to_date(self.out, name, left, right))
        self.assertEqual(collect.size_of(os.path.join(self.out, "gone.pdf")), "")
        self.assertEqual(collect.size_of(os.path.join(self.out, name)), 1)

    def test_a_pair_another_build_holds_is_skipped_and_counted(self):
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs[:1], self.out, builder=lambda left, right: None, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
        self.assertEqual(n, {"built": 0, "failed": 1, "skipped": 1, "kept": 0, "removed": 0, "deferred": 0})   # held and still without a book: listed in FAILED.txt
        self.assertEqual(list(csv.DictReader(open(os.path.join(self.out, "INDEX.csv")))), [])

    def test_a_held_pair_still_without_a_book_at_the_end_is_listed_as_failed(self):
        """Several builders on one set: one of them skips a pair another holds. If that pair has no book
        when this run ends (the holder failed), this run's FAILED.txt says so instead of hiding it; if
        the holder finished meanwhile, the book's row is taken and nothing is listed."""
        def held(left, right):
            return None
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs[:1], self.out, builder=held, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
        self.assertEqual((n["skipped"], n["failed"]), (1, 1))                                               # `failed` counts the lines of FAILED.txt
        self.assertIn("tlg0001.tlg001.kit-eng1\tanother build held it and had left no book", open(os.path.join(self.out, "FAILED.txt")).read())
        self.assertIn("1 pair(s) listed in `FAILED.txt`", open(os.path.join(self.out, "README.md")).read())
        with override_settings(PDF_CACHE_DIR=self.cache):                                                  # the holder finishes: its files appear
            self.builder(*self.pairs[0])
            collect.copy_out(self.out, *self.pairs[0], {"pages": 12, "units": 30, "builder": document.TEMPLATE_VERSION})
            collect.collect(self.pairs[:1], self.out, builder=held, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None, update=True)
        self.assertEqual(open(os.path.join(self.out, "FAILED.txt")).read(), "")
        self.assertEqual([r["file"] for r in csv.DictReader(open(os.path.join(self.out, "INDEX.csv")))], ["tlg0001.tlg001.test-grc1+kit-eng1.pdf"])

    def test_update_keeps_fresh_pdfs_rebuilds_stale_ones_and_merges_the_index(self):
        calls = []

        def builder(left, right):
            calls.append(str(right.urn))
            return self.builder(left, right)
        name = "tlg0001.tlg001.test-grc1+kit-eng1.pdf"
        with override_settings(PDF_CACHE_DIR=self.cache):
            first = collect.collect(self.pairs[:1], self.out, builder=builder, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
            # the second run adds the failing pair: the first PDF is kept, not rebuilt, and its row stays
            second = collect.collect(self.pairs, self.out, builder=builder, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None, update=True)
        self.assertEqual((first["built"], second), (1, {"built": 0, "failed": 1, "skipped": 0, "kept": 1, "removed": 0, "deferred": 0}))
        self.assertEqual(calls, ["urn:cts:greekLit:tlg0001.tlg001.kit-eng1", "urn:cts:greekLit:tlg0002.tlg001.kit-eng1"])
        self.assertEqual([r["file"] for r in csv.DictReader(open(os.path.join(self.out, "INDEX.csv")))], [name])
        self.assertIn("1 book file(s) (0 built on the last run, the rest kept from earlier runs)", open(os.path.join(self.out, "README.md")).read())
        # the translation's file is newer than the PDF (a re-export): the stale PDF goes and the pair is built again
        old = os.path.getmtime(self.pairs[0][1].metadata.path) - 100
        os.utime(os.path.join(self.out, name), (old, old))
        self.assertFalse(collect.up_to_date(self.out, name, *self.pairs[0]))
        with override_settings(PDF_CACHE_DIR=self.cache):
            third = collect.collect(self.pairs[:1], self.out, builder=builder, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None, update=True)
        self.assertEqual(third, {"built": 1, "failed": 0, "skipped": 0, "kept": 0, "removed": 0, "deferred": 0})
        self.assertEqual(len(calls), 3)
        self.assertTrue(collect.up_to_date(self.out, name, *self.pairs[0]))
        # without update every pair is built again and the index is this run's alone
        with override_settings(PDF_CACHE_DIR=self.cache):
            fourth = collect.collect(self.pairs[:1], self.out, builder=builder, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
        self.assertEqual(fourth["kept"], 0)
        self.assertEqual(len(calls), 4)

    def test_builders_beside_each_other_agree_on_the_index(self):
        """A book another builder finishes during the run (held when this run reached it, present in the set
        at the end) gets its row from its files, so two collectors over one directory write the same index."""
        with override_settings(PDF_CACHE_DIR=self.cache):
            collect.collect(self.pairs[:1], self.out, builder=self.builder, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
            # the second pair's book appears in the set while this run holds nothing of it: built by a neighbour
            def neighbour(left, right):
                if "tlg0002" in str(left.urn):
                    name = "tlg0002.tlg001.test-grc1+kit-eng1"
                    open(os.path.join(self.out, name + ".pdf"), "wb").write(b"%PDF-1.7 fake")
                    json.dump({"pages": 3, "units": 1, "builder": document.TEMPLATE_VERSION, "print": {"status": "printable"}}, open(os.path.join(self.out, name + ".json"), "w"))
                    return None
                return self.builder(left, right)
            n = collect.collect(self.pairs, self.out, builder=neighbour, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None, update=True)
            rows = list(csv.DictReader(open(os.path.join(self.out, "INDEX.csv"))))
        self.assertEqual((n["kept"], n["skipped"]), (1, 1))
        self.assertEqual([(r["file"], r["pages"]) for r in rows], [("tlg0001.tlg001.test-grc1+kit-eng1.pdf", "12"), ("tlg0002.tlg001.test-grc1+kit-eng1.pdf", "3")])

    def test_a_pair_with_no_words_on_one_side_is_a_failure(self):
        def builder(left, right):
            r = self.builder(left, right)
            r.update({"source_words": 0, "translation_words": 1828})
            return r
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs[:1], self.out, builder=builder, read_header=lambda p: {}, log=lambda s: None, err=lambda s: None)
        self.assertEqual((n["built"], n["failed"]), (0, 1))
        self.assertIn("no source words against 1828 translation words", open(os.path.join(self.out, "FAILED.txt")).read())
        self.assertFalse(os.path.exists(os.path.join(self.out, "tlg0001.tlg001.test-grc1+kit-eng1.pdf")))
        self.assertEqual(collect.empty_side({"source_words": 5, "translation_words": 0, "right": "urn:x"}), "no translation words against 5 source words: the translation's words were not found")
        self.assertEqual(collect.empty_side({"source_words": 5, "translation_words": 0, "right": ""}), "")   # one text alone: no translation side
        self.assertEqual(collect.empty_side({"source_words": 0, "translation_words": 0}), "")              # no units at all: not this failure
        self.assertEqual(collect.empty_side({"source_words": 0, "translation_words": 0, "units": 19}),    # units but no words on either side: a blank book, never served
                         "no words on either side in 19 units: neither edition's words were found by the pairing")

    def test_a_cache_entry_with_a_failed_builds_report_is_a_failure(self):
        """A builder that reads back a cache entry whose report is a failed build's (its PDF left by one
        builder, its report by another that collided with it) has no book to hand over: the pair is
        listed in FAILED.txt and tried again on the next run, and nothing of it is copied out."""
        def builder(left, right):
            self.builder(left, right)
            return {"error": "[Errno 2] No such file or directory: 'x.cover.pdf'", "left": str(left.urn), "right": str(right.urn)}
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs[:1], self.out, builder=builder, read_header=lambda p: {}, log=lambda s: None, err=lambda s: None)
        self.assertEqual((n["built"], n["failed"]), (0, 1))
        self.assertIn("No such file or directory", open(os.path.join(self.out, "FAILED.txt")).read())
        self.assertFalse(os.path.exists(os.path.join(self.out, "tlg0001.tlg001.test-grc1+kit-eng1.pdf")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "tlg0001.tlg001.test-grc1+kit-eng1.json")))

    def test_a_pdf_of_another_build_is_stale(self):
        name = "tlg0001.tlg001.test-grc1+kit-eng1.pdf"
        with override_settings(PDF_CACHE_DIR=self.cache):
            collect.collect(self.pairs[:1], self.out, builder=self.builder, read_header=lambda p: {}, log=lambda s: None, err=lambda s: None)
            self.assertTrue(collect.up_to_date(self.out, name, *self.pairs[0]))
            with open(os.path.join(self.out, name[:-4] + ".json"), "w") as f:
                json.dump({"pages": 12, "builder": "000000000000"}, f)      # made by other code: the words may differ
            self.assertFalse(collect.up_to_date(self.out, name, *self.pairs[0]))
            n = collect.collect(self.pairs[:1], self.out, builder=self.builder, read_header=lambda p: {}, log=lambda s: None, err=lambda s: None, update=True)
        self.assertEqual((n["built"], n["kept"]), (1, 0))
        self.assertEqual(json.load(open(os.path.join(self.out, name[:-4] + ".json")))["builder"], document.TEMPLATE_VERSION)
        os.remove(os.path.join(self.out, name[:-4] + ".json"))                 # no report at all: stale too
        self.assertFalse(collect.up_to_date(self.out, name, *self.pairs[0]))

    def test_a_stale_pdf_whose_rebuild_fails_is_removed_and_listed(self):
        with override_settings(PDF_CACHE_DIR=self.cache):
            collect.collect(self.pairs[:1], self.out, builder=self.builder, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
        name = "tlg0001.tlg001.test-grc1+kit-eng1.pdf"
        old = os.path.getmtime(self.pairs[0][0].metadata.path) - 100
        os.utime(os.path.join(self.out, name), (old, old))

        def failing(left, right):
            raise RuntimeError("typst: no")
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs[:1], self.out, builder=failing, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None, update=True)
        self.assertEqual(n, {"built": 0, "failed": 1, "skipped": 0, "kept": 0, "removed": 0, "deferred": 0})
        self.assertFalse(os.path.exists(os.path.join(self.out, name)))
        self.assertEqual(list(csv.DictReader(open(os.path.join(self.out, "INDEX.csv")))), [])
        self.assertIn("typst: no", open(os.path.join(self.out, "FAILED.txt")).read())

    def test_update_makes_the_directory_exactly_the_pairs_given(self):
        other = "tlg0002.tlg001.test-grc1+kit-eng1.pdf"
        with override_settings(PDF_CACHE_DIR=self.cache):
            n = collect.collect(self.pairs, self.out, builder=self.builder_second, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
            self.assertEqual((n["built"], n["removed"]), (2, 0))
            # the second pair leaves the set: its PDF, report and row go; the first is kept
            n = collect.collect(self.pairs[:1], self.out, builder=self.builder_second, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None, update=True)
        self.assertEqual(n, {"built": 0, "failed": 0, "skipped": 0, "kept": 1, "removed": 1, "deferred": 0})
        self.assertFalse(os.path.exists(os.path.join(self.out, other)))
        self.assertFalse(os.path.exists(os.path.join(self.out, other[:-4] + ".json")))
        self.assertEqual([r["file"] for r in csv.DictReader(open(os.path.join(self.out, "INDEX.csv")))], ["tlg0001.tlg001.test-grc1+kit-eng1.pdf"])

    def test_a_run_from_a_list_keeps_the_books_of_pairs_the_library_still_holds(self):
        """Two builds on one set with different lists (a queue's refresh with its current list, a backlog build
        from an earlier copy of it): a book of a pair not in this run's list but still in the library (`known`)
        stays; only a pair the library no longer holds is removed, as without a list."""
        other = "tlg0002.tlg001.test-grc1+kit-eng1.pdf"
        with override_settings(PDF_CACHE_DIR=self.cache):
            collect.collect(self.pairs, self.out, builder=self.builder_second, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None)
            n = collect.collect(self.pairs[:1], self.out, builder=self.builder_second, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None,
                                update=True, known=self.pairs[1:])
            self.assertEqual(n, {"built": 0, "failed": 0, "skipped": 0, "kept": 1, "removed": 0, "deferred": 0})
            self.assertTrue(os.path.exists(os.path.join(self.out, other)))
            self.assertEqual([r["file"] for r in csv.DictReader(open(os.path.join(self.out, "INDEX.csv")))], ["tlg0001.tlg001.test-grc1+kit-eng1.pdf", other])
            n = collect.collect(self.pairs[:1], self.out, builder=self.builder_second, read_header=lambda p: {}, log=lambda m: None, err=lambda m: None,
                                update=True, known=[])                                     # the second pair left the library
        self.assertEqual(n["removed"], 1)
        self.assertFalse(os.path.exists(os.path.join(self.out, other)))

    def builder_second(self, left, right):
        p = cache.paths(cache.key(left, right))["pdf"]
        with open(p, "wb") as f:
            f.write(b"%PDF-1.7 fake")
        return {"pages": 3, "units": 4, "seconds": 1.0, "bytes": 13, "left": str(left.urn), "right": str(right.urn), "builder": document.TEMPLATE_VERSION}

    def test_folder_files_are_written_whole_or_not_at_all(self):
        p = os.path.join(self.tmp.name, "INDEX.csv")
        collect.write_whole(p, lambda f: f.write("a,b\n1,2\n"))
        self.assertEqual(open(p, encoding="utf-8").read(), "a,b\n1,2\n")
        def dies(f):
            f.write("a,b\n")
            raise RuntimeError("the writer died")
        with self.assertRaises(RuntimeError):
            collect.write_whole(p, dies)
        self.assertEqual(open(p, encoding="utf-8").read(), "a,b\n1,2\n")
        self.assertEqual([n for n in os.listdir(self.tmp.name) if ".part-" in n], [])

    def test_label_matches_prefix_or_whole(self):
        self.assertTrue(collect.label_matches("kit-", "kit-eng1-high"))
        self.assertTrue(collect.label_matches("kit-eng1", "kit-eng1-high"))
        self.assertFalse(collect.label_matches("kit-eng1", "kit-eng1-high", exact=True))
        self.assertTrue(collect.label_matches("kit-eng1", "kit-eng1", exact=True))
