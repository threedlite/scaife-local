"""The PDF routes (sv_pdl/localpdf/views.py) and the cache (cache.py) with the resolver and
the typesetter replaced by fakes: what is served, when a build runs in the request, when
the waiting page answers instead, and how the cache keys, claims and evicts."""
import os
import tempfile
import time
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase, override_settings

from sv_pdl.localpdf import build, cache, document, views


def fake_text(urn, path):
    u = SimpleNamespace(reference=None)
    u.__str__ = lambda self: urn
    t = SimpleNamespace(urn=mock.MagicMock(), metadata=SimpleNamespace(path=path), lang="grc", human_lang="Greek", kind="edition", label="L")
    t.urn.__str__ = lambda self: urn
    t.urn.upTo = lambda kind: ".".join(urn.split(".")[:2])
    t.ancestors = lambda: [SimpleNamespace(label="Nobody"), SimpleNamespace(label="On Nothing")]
    return t


class ViewTests(SimpleTestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.override = override_settings(PDF_CACHE_DIR=self.d, PDF_SYNC_BYTES=100, PDF_BUILD_TIMEOUT=60, PDF_CACHE_MAX_MB=1024)
        self.override.enable()
        self.left_path, self.right_path = os.path.join(self.d, "l.xml"), os.path.join(self.d, "r.xml")
        for p in (self.left_path, self.right_path):
            with open(p, "w") as f:
                f.write("<TEI/>" * 5)      # 30 bytes each: together under PDF_SYNC_BYTES
        self.L = "urn:cts:greekLit:tlg9999.tlg001.perseus-grc1"
        self.R = "urn:cts:greekLit:tlg9999.tlg001.kit-eng1"
        self.texts = {self.L: fake_text(self.L, self.left_path), self.R: fake_text(self.R, self.right_path)}

        def text_for(urn):
            if urn.count(":") > 3:        # a passage reference after the version
                raise ValueError("whole works only")
            return self.texts[urn]
        self.p = mock.patch.object(document, "text_for", side_effect=text_for)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.override.disable()

    def _built(self, left, right=None, page=None):
        p = cache.paths(cache.key(left, right, page))
        with open(p["pdf"], "wb") as f:
            f.write(b"%PDF-1.7 fake")
        with open(p["report"], "w") as f:
            f.write('{"pages": 3}')
        return {"pages": 3}

    def test_a_reference_in_the_urn_and_a_bad_output_are_refused(self):
        self.assertEqual(self.client.get(f"/library/pdf/{self.L}:1.1/").status_code, 400)
        self.assertEqual(self.client.get(f"/library/pdf/{self.L}/?output=booklet").status_code, 400)

    def test_a_small_pair_builds_in_the_request_and_is_served_as_a_download(self):
        with mock.patch.object(build, "build", side_effect=self._built) as b:
            r = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/")
        self.assertEqual(b.call_count, 1)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn('attachment; filename="tlg9999.tlg001.perseus-grc1+kit-eng1.pdf"', r["Content-Disposition"])
        self.assertEqual(b"".join(r.streaming_content), b"%PDF-1.7 fake")
        with mock.patch.object(build, "build") as b2:                 # cached: no second build
            r = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/")
        self.assertEqual(b2.call_count, 0)
        self.assertEqual(r.status_code, 200)
        r = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/status/")
        s = r.json()
        self.assertEqual((s["state"], s["report"]["pages"], s["synchronous"]), ("ready", 3, True))
        self.assertIn("no-store", r["Cache-Control"])          # never cached by the site-wide cache middleware

    def test_a_large_pair_starts_a_background_build_and_answers_with_the_waiting_page(self):
        with open(self.left_path, "w") as f:
            f.write("x" * 200)
        with mock.patch.object(build, "start_background") as bg:
            r = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/")
        self.assertEqual(bg.call_count, 1)
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r["Refresh"], "15")
        self.assertIn("no-store", r["Cache-Control"])
        self.assertIn("Preparing the PDF", r.content.decode())
        self.assertIn("Nobody, On Nothing: perseus-grc1 with kit-eng1", r.content.decode())

    def test_a_build_in_progress_is_not_started_twice_and_a_stale_marker_is_ignored(self):
        p = cache.paths(cache.key(self.texts[self.L], self.texts[self.R]))
        self.assertTrue(cache.claim(p))
        with mock.patch.object(build, "build") as b:
            r = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/")
        self.assertEqual((r.status_code, b.call_count), (202, 0))
        self.assertEqual(self.client.get(f"/library/pdf/{self.L}/with/{self.R}/status/").json()["state"], "building")
        os.utime(p["building"], (time.time() - 120, time.time() - 120))       # older than PDF_BUILD_TIMEOUT
        self.assertFalse(cache.is_building(p))
        self.assertTrue(cache.claim(p))        # a stale marker is taken over
        with open(p["building"], "w") as f:
            f.write("999999999")               # a writer that no longer exists (a container restart)
        self.assertFalse(cache.is_building(p))
        cache.release(p)

    def test_a_changed_edition_file_misses_the_cache(self):
        k1 = cache.key(self.texts[self.L], self.texts[self.R])
        with open(self.left_path, "a") as f:
            f.write("<!-- re-exported -->")
        self.assertNotEqual(k1, cache.key(self.texts[self.L], self.texts[self.R]))
        self.assertNotEqual(k1, cache.key(self.texts[self.L], None))
        self.assertNotEqual(k1, cache.key(self.texts[self.L], self.texts[self.R], page="half-letter"))

    def test_sheets_are_imposed_from_the_pages_file_once(self):
        self._built(self.texts[self.L], self.texts[self.R])
        def fake_sheets(src, dst):
            with open(dst, "wb") as f:
                f.write(b"%PDF sheets")
            return 2
        with mock.patch("sv_pdl.localpdf.views.impose.sheets", side_effect=fake_sheets) as imp:
            r1 = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/?output=sheets")
            r2 = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/?output=sheets")
        self.assertEqual(imp.call_count, 1)
        self.assertEqual(b"".join(r1.streaming_content), b"%PDF sheets")
        self.assertIn("perseus-grc1+kit-eng1.sheets.pdf", r2["Content-Disposition"])

    def test_eviction_removes_the_least_recently_served_first(self):
        for i, (age, size) in enumerate([(300, 10), (100, 10), (200, 10)]):
            p = os.path.join(self.d, f"k{i}.pdf")
            with open(p, "wb") as f:
                f.write(b"x" * size)
            os.utime(p, (time.time() - age, time.time() - age))
        removed = cache.evict(max_mb=20 / (1024 * 1024))
        self.assertEqual(removed, ["k0.pdf"])
        self.assertEqual(cache.evict(max_mb=0), ["k2.pdf", "k1.pdf"])

    def test_a_failed_last_attempt_is_shown_on_the_waiting_page(self):
        with open(self.left_path, "w") as f:
            f.write("x" * 200)
        p = cache.paths(cache.key(self.texts[self.L], self.texts[self.R]))
        os.makedirs(self.d, exist_ok=True)
        with open(p["report"], "w") as f:
            f.write('{"error": "typst said no"}')
        with mock.patch.object(build, "start_background"):
            r = self.client.get(f"/library/pdf/{self.L}/with/{self.R}/")
        self.assertEqual(r.status_code, 202)
        self.assertIn("typst said no", r.content.decode())
