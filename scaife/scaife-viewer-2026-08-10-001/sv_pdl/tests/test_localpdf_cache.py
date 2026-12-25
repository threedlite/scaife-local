"""The PDF cache (sv_pdl/localpdf/cache.py): eviction by build, least recently served first, never a
build younger than the build timeout, never a file that young or a build in progress, and never an error
over a file another builder took meanwhile; building markers from another host trusted for the timeout."""
import os
import tempfile
import time
from unittest import mock

from django.test import SimpleTestCase, override_settings

from sv_pdl.localpdf import cache


class CacheTests(SimpleTestCase):
    def test_eviction_removes_whole_old_builds_and_spares_young_ones(self):
        with tempfile.TemporaryDirectory() as d, override_settings(PDF_CACHE_DIR=d, PDF_BUILD_TIMEOUT=1800):
            old = time.time() - 7200
            for k, age in (("a" * 24, old), ("b" * 24, old + 60), ("c" * 24, None)):          # c is young
                for name in (f"{k}.pdf", f"{k}.cover.pdf", f"{k}.vol1.pdf", f"{k}.json"):
                    with open(os.path.join(d, name), "wb") as f:
                        f.write(b"x" * (100 if name.endswith(".json") else 1000))
                    if age:
                        os.utime(os.path.join(d, name), (age, age))
            removed = cache.evict(max_mb=4000 / 1024 / 1024)                                        # room for about one build
            self.assertEqual(sorted(removed), sorted(["a" * 24 + ".cover.pdf", "a" * 24 + ".pdf", "a" * 24 + ".vol1.pdf", "b" * 24 + ".cover.pdf", "b" * 24 + ".pdf", "b" * 24 + ".vol1.pdf"]))
            self.assertFalse(os.path.exists(os.path.join(d, "a" * 24 + ".json")))                  # the report goes with its build
            self.assertTrue(os.path.exists(os.path.join(d, "c" * 24 + ".pdf")))                     # young: kept though over the cap

    def test_eviction_beside_another_builder_passes_over_what_it_cannot_take(self):
        """Several builders evict against one volume: a file gone since the listing is passed over,
        a build in progress (its marker standing) and any file younger than the timeout stay, even
        inside a build old enough to go (a second builder setting that key again has just written it)."""
        with tempfile.TemporaryDirectory() as d, override_settings(PDF_CACHE_DIR=d, PDF_BUILD_TIMEOUT=1800):
            old = time.time() - 7200
            for k in ("a" * 24, "b" * 24, "c" * 24):
                for name in (f"{k}.pdf", f"{k}.cover.pdf", f"{k}.json"):
                    with open(os.path.join(d, name), "wb") as f:
                        f.write(b"x" * (100 if name.endswith(".json") else 1000))
                    os.utime(os.path.join(d, name), (old, old))
            open(os.path.join(d, "b" * 24 + ".building"), "w").write("1@otherhost")              # b: being set again elsewhere
            os.utime(os.path.join(d, "c" * 24 + ".json"), None)                                   # c: its report just rewritten by another builder
            real = os.listdir
            with mock.patch.object(cache.os, "listdir", side_effect=lambda path: real(path) + ["d" * 24 + ".pdf", "d" * 24 + ".cover.pdf"]):   # listed, gone
                removed = cache.evict(max_mb=1 / 1024 / 1024)
            self.assertEqual(sorted(removed), sorted(["a" * 24 + ".cover.pdf", "a" * 24 + ".pdf", "c" * 24 + ".cover.pdf", "c" * 24 + ".pdf"]))
            self.assertTrue(os.path.exists(os.path.join(d, "b" * 24 + ".pdf")))                   # held: untouched
            self.assertTrue(os.path.exists(os.path.join(d, "c" * 24 + ".json")))                   # young: kept though its build went
            self.assertFalse(os.path.exists(os.path.join(d, "a" * 24 + ".json")))

    def test_clear_removes_every_file_of_one_build(self):
        with tempfile.TemporaryDirectory() as d, override_settings(PDF_CACHE_DIR=d):
            for name in ("k.pdf", "k.cover.pdf", "k.vol1.pdf", "k.vol1.cover.pdf", "k.sheets.pdf", "k.json", "kk.pdf", "k.building"):
                open(os.path.join(d, name), "w").close()
            cache.clear("k")
            self.assertEqual(sorted(os.listdir(d)), ["k.building", "kk.pdf"])

    def test_a_marker_from_another_host_is_trusted_for_the_timeout(self):
        with tempfile.TemporaryDirectory() as d, override_settings(PDF_CACHE_DIR=d, PDF_BUILD_TIMEOUT=1800):
            p = cache.paths("k" * 24)
            with open(p["building"], "w") as f:
                f.write("424242@otherhost")
            self.assertTrue(cache.is_building(p))                                                    # its pid cannot be seen from here
            with open(p["building"], "w") as f:
                f.write("424242")                                                                    # this host, a pid long gone
            self.assertFalse(cache.is_building(p))
            self.assertTrue(cache.claim(p))
            with open(p["building"]) as f:
                self.assertRegex(f.read(), r"^\d+@\S+$")
