"""scripts/stop-stack.sh: the compose command it runs (STOP_DRY_RUN prints it and stops), with every variable the
override file reads set, the `oga` profile on, and bootstrap.sh's defaults for the unset ones."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def run(tmp, args, env_extra):
    """A copy of the script in a bare repository tree `tmp`, with a stub pdf-backlog.sh reporting no containers."""
    os.makedirs(os.path.join(tmp, "scripts"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "scaife", "scaife-viewer-2026-08-10-001"), exist_ok=True)
    shutil.copy(os.path.join(HERE, "stop-stack.sh"), os.path.join(tmp, "scripts", "stop-stack.sh"))
    with open(os.path.join(tmp, "scripts", "pdf-backlog.sh"), "w") as f:
        f.write("#!/bin/bash\nexit 0\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SCAIFE_")}
    env.update(env_extra, STOP_DRY_RUN="1")
    return subprocess.run(["bash", "scripts/stop-stack.sh"] + args, cwd=tmp, env=env, capture_output=True, text=True)


class StopStackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.realpath(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_the_given_data_sources_set_every_path_the_override_reads_and_the_oga_profile_is_on(self):
        r = run(self.tmp, [], {"SCAIFE_DATA_SOURCES": "/srv/ds"})
        self.assertEqual(r.returncode, 0, r.stderr)
        line = r.stdout.replace(self.tmp, self.root)
        self.assertIn("dry run: COMPOSE_PROFILES=oga SCAIFE_REPO_ROOT=%s SCAIFE_DATA_SOURCES=/srv/ds SCAIFE_OGA_CORPORA=/srv/ds/oga-corpora "
                      "SCAIFE_AUDIO_SOURCES=/srv/ds/audio docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.override.local.yml down" % self.root, line)

    def test_without_variables_the_defaults_are_the_bootstraps(self):
        r = run(self.tmp, [], {})
        self.assertEqual(r.returncode, 0, r.stderr)
        line = r.stdout.replace(self.tmp, self.root)
        self.assertIn("SCAIFE_DATA_SOURCES=%s/data-sources SCAIFE_OGA_CORPORA=%s/data-sources/oga-corpora SCAIFE_AUDIO_SOURCES=%s/data-sources/audio" % (self.root, self.root, self.root), line)

    def test_given_oga_and_audio_paths_are_kept(self):
        r = run(self.tmp, [], {"SCAIFE_DATA_SOURCES": "/srv/ds", "SCAIFE_OGA_CORPORA": "/srv/oga", "SCAIFE_AUDIO_SOURCES": "/srv/audio"})
        self.assertIn("SCAIFE_OGA_CORPORA=/srv/oga SCAIFE_AUDIO_SOURCES=/srv/audio docker compose", r.stdout)

    def test_an_argument_is_refused(self):
        self.assertEqual(run(self.tmp, ["oga"], {}).returncode, 2)


if __name__ == "__main__":
    unittest.main()
