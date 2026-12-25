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

    def test_the_repositorys_own_list_names_the_six_corpora_the_viewer_mounts(self):
        d = tempfile.mkdtemp()
        try:
            r = subprocess.run(["bash", os.path.join(HERE, "fetch-data.sh"), "--plan"], cwd=ROOT,
                               env=dict(os.environ, SCAIFE_DATA_SOURCES=d), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for name in ("canonical-greekLit", "canonical-latinLit", "canonical-pdlrefwk", "First1KGreek", "pta_data"):
                self.assertIn("clone      %s/%s  <-  https://github.com/" % (d, name), r.stdout)
            self.assertIn("leave out  %s/kit-texts" % d, r.stdout)
        finally:
            shutil.rmtree(d)

    def test_a_missing_list_is_an_error(self):
        r = plan("", "/nonexistent", {"SCAIFE_CORPORA_CONF": "/nonexistent/corpora.conf"})
        self.assertEqual(r.returncode, 1); self.assertIn("corpora.conf is missing", r.stderr)


if __name__ == "__main__":
    unittest.main()
