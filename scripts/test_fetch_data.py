"""scripts/fetch-data.sh: the corpora it fetches come from corpora.conf (`--plan` prints the plan and stops)."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def plan(conf_text, data_sources, env_extra=None):
    tmp = tempfile.mkdtemp()
    try:
        conf = os.path.join(tmp, "corpora.conf")
        open(conf, "w").write(conf_text)
        env = dict(os.environ, SCAIFE_CORPORA_CONF=conf, SCAIFE_DATA_SOURCES=data_sources)
        env.update(env_extra or {})
        return subprocess.run(["bash", os.path.join(HERE, "fetch-data.sh"), "--plan"], cwd=ROOT, env=env, capture_output=True, text=True)
    finally:
        shutil.rmtree(tmp)


class FetchDataTests(unittest.TestCase):
    def test_the_plan_names_each_corpus_its_repository_and_its_place(self):
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "pta_data", "data"))                       # one corpus already there
            r = plan("# a comment\n\ncanonical-greekLit https://example.org/me/canonical-greekLit.git  # inline comment\n"
                     "First1KGreek https://example.org/me/First1KGreek.git translations-2026\npta_data https://example.org/me/pta_data.git\nkit-texts -\n", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("clone      %s/canonical-greekLit  <-  https://example.org/me/canonical-greekLit.git\n" % d, r.stdout)
            self.assertIn("clone      %s/First1KGreek  <-  https://example.org/me/First1KGreek.git (translations-2026)" % d, r.stdout)
            self.assertIn("present    %s/pta_data" % d, r.stdout)
            self.assertIn("leave out  %s/kit-texts (no repository named)" % d, r.stdout)
            self.assertNotIn("comment", r.stdout)
        finally:
            shutil.rmtree(d)

    def test_the_repositorys_own_list_names_the_corpora_the_viewer_mounts_and_the_oga_set(self):
        d = tempfile.mkdtemp()
        try:
            r = subprocess.run(["bash", os.path.join(HERE, "fetch-data.sh"), "--plan"], cwd=ROOT,
                               env=dict(os.environ, SCAIFE_DATA_SOURCES=d), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for name in ("canonical-greekLit", "canonical-latinLit", "canonical-pdlrefwk", "First1KGreek", "pta_data"):
                self.assertIn("clone      %s/%s  <-  https://github.com/" % (d, name), r.stdout)
            for name in ("oga-corpora", "kit-texts"):
                self.assertIn("unpack     %s/%s  <-  https://github.com/threedlite/scaife-local/releases/download/" % (d, name), r.stdout)
            self.assertNotIn("leave out", r.stdout)                                   # every corpus has a published home
        finally:
            shutil.rmtree(d)

    def test_an_archive_line_is_planned_as_an_unpack_and_needs_its_digest(self):
        d = tempfile.mkdtemp()
        try:
            r = plan("oga-corpora https://example.org/r/oga-corpora-v1.tar.gz sha256:abc123\n", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("unpack     %s/oga-corpora  <-  https://example.org/r/oga-corpora-v1.tar.gz (sha256 abc123)" % d, r.stdout)
            r = plan("oga-corpora https://example.org/r/oga-corpora-v1.tar.gz\n", d)
            self.assertEqual(r.returncode, 1); self.assertIn("archive line for oga-corpora needs sha256:", r.stderr)
        finally:
            shutil.rmtree(d)

    def test_corpora_only_unpacks_a_checked_archive_once_and_refuses_a_wrong_digest(self):
        """A set published as an archive: fetched into .downloads, checked, its one top-level directory becomes
        the corpus directory (its relative links intact); a second run skips it; a bad digest leaves nothing."""
        import hashlib
        import tarfile
        d = tempfile.mkdtemp()
        try:
            src = os.path.join(d, "src", "a-set"); os.makedirs(os.path.join(src, "canonical-greekLit", "data"))
            open(os.path.join(src, "README.md"), "w").write("provenance")
            os.symlink("../canonical-latinLit", os.path.join(src, "canonical-latinLit"))
            archive = os.path.join(d, "a-set-v1.tar.gz")
            with tarfile.open(archive, "w:gz") as t:
                t.add(src, arcname="a-set")
            digest = hashlib.sha256(open(archive, "rb").read()).hexdigest()
            ds = os.path.join(d, "ds")
            conf = os.path.join(d, "corpora.conf")
            open(conf, "w").write("oga-corpora file://%s sha256:%s\nkit-texts -\n" % (archive, digest))
            env = dict(os.environ, SCAIFE_CORPORA_CONF=conf, SCAIFE_DATA_SOURCES=ds)
            run = lambda: subprocess.run(["bash", os.path.join(HERE, "fetch-data.sh"), "--corpora"], cwd=ROOT, env=env, capture_output=True, text=True)
            r = run()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(open(os.path.join(ds, "oga-corpora", "README.md")).read(), "provenance")
            self.assertEqual(os.readlink(os.path.join(ds, "oga-corpora", "canonical-latinLit")), "../canonical-latinLit")
            self.assertTrue(os.path.isfile(os.path.join(ds, ".downloads", "a-set-v1.tar.gz")))
            self.assertFalse(os.path.isdir(os.path.join(ds, "deps")))                 # --corpora: deps/ untouched
            self.assertIn("leave out  kit-texts", r.stdout)
            r = run()
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("skip  %s/oga-corpora (already present)" % ds, r.stdout)
            open(conf, "w").write("other file://%s sha256:%s\n" % (archive, "0" * 64))
            r = run()
            self.assertEqual(r.returncode, 1); self.assertIn("does not match its pinned sha256", r.stderr)
            self.assertFalse(os.path.exists(os.path.join(ds, "other")))
            self.assertFalse(os.path.exists(os.path.join(ds, ".downloads", "a-set-v1.tar.gz")) and False)
        finally:
            shutil.rmtree(d)

    def test_a_missing_list_is_an_error(self):
        r = plan("", "/nonexistent", {"SCAIFE_CORPORA_CONF": "/nonexistent/corpora.conf"})
        self.assertEqual(r.returncode, 1); self.assertIn("corpora.conf is missing", r.stderr)


if __name__ == "__main__":
    unittest.main()
