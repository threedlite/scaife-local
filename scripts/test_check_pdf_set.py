"""Host-side tests for scripts/check-pdf-set.py on an invented hand-over set.

Run from the repo root:  python3 -m unittest scripts/test_check_pdf_set.py
"""
import csv
import importlib.util
import json
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("check_pdf_set", os.path.join(HERE, "check-pdf-set.py"))
cps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cps)

GOOD = {"inside": 0.54, "outside": 0.504, "top": 0.567, "bottom": 0.665}


def report(pages=100, status="printable", margins=GOOD, gutter=0.5, builder="abc123", volumes=(), error=None):
    r = {"pages": pages, "units": 10, "builder": builder, "print": {"status": status, "margins_in": margins, "gutter_in": gutter, "cover": True}, "volumes": list(volumes)}
    if error:
        r = {"error": error, "left": "l", "right": "r"}
    return r


class CheckPdfSetTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.rows = []

    def tearDown(self):
        shutil.rmtree(self.d)

    def book(self, base, rep, cover=True, volumes=()):
        open(os.path.join(self.d, base + ".pdf"), "w").write("%PDF")
        json.dump(rep, open(os.path.join(self.d, base + ".json"), "w"))
        if cover:
            open(os.path.join(self.d, base + ".cover.pdf"), "w").write("%PDF")
        self.rows.append({"file": base + ".pdf", "print": rep.get("print", {}).get("status", ""), "volume": ""})
        for n in volumes:
            open(os.path.join(self.d, f"{base}.vol{n}.pdf"), "w").write("%PDF")
            open(os.path.join(self.d, f"{base}.vol{n}.cover.pdf"), "w").write("%PDF")
            self.rows.append({"file": f"{base}.vol{n}.pdf", "print": "printable", "volume": f"{n} of {len(volumes)}"})

    def finish(self, failed=""):
        with open(os.path.join(self.d, "INDEX.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["file", "print", "volume"]); w.writeheader(); w.writerows(self.rows)
        open(os.path.join(self.d, "FAILED.txt"), "w").write(failed)
        open(os.path.join(self.d, "README.md"), "w").write("# set\n")

    def test_a_complete_current_set_has_no_findings(self):
        self.book("tlg0001.tlg001.perseus-grc2+kit-eng1", report())
        vols = [{"n": 1, "of": 2, "pages": 500, "gutter_in": 0.625, "margins_in": {**GOOD, "inside": 0.66}, "status": "printable"},
                {"n": 2, "of": 2, "pages": 480, "gutter_in": 0.625, "margins_in": {**GOOD, "inside": 0.66}, "status": "printable"}]
        self.book("tlg0002.tlg001.1st1K-grc1+kit-eng1", report(pages=980, status="over 828 pages: printable as 2 volumes", volumes=vols), cover=False, volumes=(1, 2))
        self.finish()
        urns = ["urn:cts:greekLit:tlg0001.tlg001.kit-eng1", "urn:cts:greekLit:tlg0002.tlg001.kit-eng1"]
        findings, s = cps.check(self.d, urns, "abc123")
        self.assertEqual(findings, [])
        # a queue's list names every level's editions; with the label only this set's are expected
        findings, s2 = cps.check(self.d, urns + ["urn:cts:greekLit:tlg0002.tlg001.kit-eng1-medium"], "abc123", label="kit-eng1")
        self.assertEqual((findings, s2["listed_without_book"]), ([], 0))
        findings, s2 = cps.check(self.d, urns + ["urn:cts:greekLit:tlg0002.tlg001.kit-eng1-medium"], "abc123")
        self.assertEqual(findings, ["list: no book for urn:cts:greekLit:tlg0002.tlg001.kit-eng1-medium"])
        self.assertEqual((s["books"], s["volume_files"], s["covers"], s["index_rows"], s["listed"], s["listed_without_book"]), (2, 2, 3, 4, 2, 0))
        self.assertEqual(s["builders"], {"abc123": 2})

    def test_each_fault_is_a_finding(self):
        self.book("tlg0001.tlg001.perseus-grc2+kit-eng1", report(margins={**GOOD, "outside": 0.276}))                       # ink in the margin
        self.book("tlg0003.tlg001.perseus-grc2+kit-eng1", report(builder="old999"))                                          # built by old code
        self.book("tlg0004.tlg001.perseus-grc2+kit-eng1", report(margins=None))                                              # not measured
        self.book("tlg0005.tlg001.perseus-grc2+kit-eng1", report(), cover=False)                                             # no cover
        self.book("tlg0006.tlg001.perseus-grc2+kit-eng1", report(error="typst did not finish"))                              # a failed build's report
        self.book("tlg0007.tlg001.perseus-grc2+kit-eng1", report(status="ink inside the margin (top 0.30 in, under 0.5 in): not printable", margins={**GOOD, "top": 0.3}))
        self.book("tlg0008.tlg001.perseus-grc2+kit-eng1", report(margins={**GOOD, "inside": 0.54}, gutter=0.625))             # inside under the gutter
        vols = [{"n": 1, "of": 2, "pages": 500, "gutter_in": 0.625, "margins_in": {**GOOD, "inside": 0.66}, "status": "printable"},
                {"n": 2, "of": 2, "pages": 480, "gutter_in": 0.625, "margins_in": {**GOOD, "inside": 0.66}, "status": "printable"}]
        self.book("tlg0009.tlg001.perseus-grc2+kit-eng1", report(pages=980, status="over 828 pages: printable as 2 volumes", volumes=vols), cover=False, volumes=(1,))   # volume 2 missing
        os.remove(os.path.join(self.d, "tlg0003.tlg001.perseus-grc2+kit-eng1.json"))                                         # no report at all
        self.rows.append({"file": "ghost.pdf", "print": "printable", "volume": ""})                                           # the index names a file that is not there
        self.finish(failed="urn:x + urn:y\ttypst did not finish\n")
        urns = ["urn:cts:greekLit:tlg0001.tlg001.kit-eng1", "urn:cts:greekLit:tlg0099.tlg001.kit-eng1"]
        findings, s = cps.check(self.d, urns, "abc123")
        text = "\n".join(findings)
        for expected in ("tlg0001.tlg001.perseus-grc2+kit-eng1.pdf: outside margin 0.276 in under 0.5 in",
                         "tlg0003.tlg001.perseus-grc2+kit-eng1.pdf: no report",
                         "tlg0004.tlg001.perseus-grc2+kit-eng1.pdf: margins not measured",
                         "tlg0005.tlg001.perseus-grc2+kit-eng1.pdf: printable but no cover",
                         "tlg0006.tlg001.perseus-grc2+kit-eng1.pdf: report is a failed build's (typst did not finish)",
                         "tlg0007.tlg001.perseus-grc2+kit-eng1.pdf: ink inside the margin (top 0.30 in, under 0.5 in): not printable",
                         "tlg0008.tlg001.perseus-grc2+kit-eng1.pdf: inside margin 0.54 in under 0.625 in",
                         "tlg0009.tlg001.perseus-grc2+kit-eng1.pdf: volume 2 of 2 missing (tlg0009.tlg001.perseus-grc2+kit-eng1.vol2.pdf)",
                         "INDEX.csv names a file that is not there: ghost.pdf",
                         "INDEX.csv has 10 rows for 8 books and 1 volume files",
                         "FAILED.txt: urn:x + urn:y\ttypst did not finish",
                         "list: no book for urn:cts:greekLit:tlg0099.tlg001.kit-eng1"):
            self.assertIn(expected, text)
        self.assertIn("tlg0007.tlg001.perseus-grc2+kit-eng1.pdf: top margin 0.3 in under 0.5 in", text)   # the measured side is named as well as the status
        self.assertEqual(s["listed_without_book"], 1)

    def test_a_set_of_two_build_codes_and_a_torn_index_are_findings(self):
        self.book("tlg0001.tlg001.perseus-grc2+kit-eng1", report(builder="abc123"))
        self.book("tlg0002.tlg001.perseus-grc2+kit-eng1", report(builder="def456"))
        self.finish()
        findings, s = cps.check(self.d)
        self.assertEqual(findings, ["more than one build code in the set: abc123 (1), def456 (1)"])
        with open(os.path.join(self.d, "INDEX.csv"), "ab") as f:
            f.write(b"\x93torn")
        findings, s = cps.check(self.d, builder="abc123")
        self.assertTrue(any(f.startswith("INDEX.csv unreadable") for f in findings), findings)
        self.assertIn("tlg0002.tlg001.perseus-grc2+kit-eng1.pdf: built by def456, not abc123", findings)

    def test_main_prints_a_summary_and_exits_by_the_findings(self):
        self.book("tlg0001.tlg001.perseus-grc2+kit-eng1", report())
        self.finish()
        import io, contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cps.main([self.d, "--builder", "abc123"])
        self.assertEqual(rc, 0); self.assertIn("OK: nothing is wrong", out.getvalue()); self.assertIn("1 books, 0 volume files, 1 covers, 1 index rows", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cps.main([self.d, "--builder", "zzz"])
        self.assertEqual(rc, 1); self.assertIn("1 finding(s)", out.getvalue())

    def test_the_summary_names_every_passage_a_rule_acted_on(self):
        r = report(); r["notes_as_text"] = ["4.12"]; r["unowed_right"] = ["9.4", "11.11"]
        self.book("tlg0001.tlg001.perseus-grc2+kit-eng1", r)
        self.book("tlg0002.tlg001.perseus-grc2+kit-eng1", report())
        self.finish()
        findings, summary = cps.check(self.d)
        self.assertEqual(findings, [])
        self.assertEqual(summary["rules"], {"notes_as_text": {"tlg0001.tlg001.perseus-grc2+kit-eng1": ["4.12"]},
                                            "unowed_right": {"tlg0001.tlg001.perseus-grc2+kit-eng1": ["9.4", "11.11"]}})
        lines = cps.rule_lines(summary["rules"])
        self.assertEqual(lines[0], "rule notes_as_text: 1 passage(s) in 1 book(s); tlg0001.tlg001.perseus-grc2+kit-eng1: 4.12")
        self.assertEqual(lines[1], "rule unowed_right: 2 passage(s) in 1 book(s); tlg0001.tlg001.perseus-grc2+kit-eng1: 9.4, 11.11")
        many = {"unowed_right": {f"b{i}": ["1"] for i in range(50)}}
        self.assertEqual(cps.rule_lines(many), ["rule unowed_right: 50 passage(s) in 50 book(s)"])   # past 40 passages, counts only
        import io, contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cps.main([self.d])
        self.assertIn("rule notes_as_text: 1 passage(s)", out.getvalue())


if __name__ == "__main__":
    unittest.main()
