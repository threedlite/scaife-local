"""Host-side tests for scripts/pdf-backlog.sh on a stub docker: what it launches, what it refuses, how it waits.

Run from the repo root:  python3 -m unittest scripts/test_pdf_backlog.py
"""
import os
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "pdf-backlog.sh")

DOCKER = r'''#!/bin/bash
# a stub docker: logs every call; `ps` prints the names in $STUB_PS_FILE; `inspect` answers by its format; `run` keeps the env file it is given
echo "$*" >> "$DOCKER_LOG"
case "$1" in
  ps) cat "$STUB_PS_FILE" ;;
  inspect) case "$3" in *Config.Image*) echo deploy-scaife-viewer ;; *Networks*) printf 'deploy_default\n' ;; *Config.Env*) printf 'A=1\nDATABASE_URL=postgres://x\n' ;; esac ;;
  run) for ((i = 1; i <= $#; i++)); do [ "${!i}" = "--env-file" ] && j=$((i + 1)) && cp "${!j}" "$DOCKER_LOG.env"; done; echo cid ;;
  cp) : ;;
esac
'''
SG = '#!/bin/bash\n# a stub sg: runs the command as the caller\nexec bash -c "$3"\n'


class PdfBacklogTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        for name, body in (("docker", DOCKER), ("sg", SG)):
            p = os.path.join(self.bin, name)
            open(p, "w").write(body); os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        self.log = os.path.join(self.d, "docker.log"); self.ps = os.path.join(self.d, "ps.txt")
        open(self.ps, "w").write("scaife-viewer\nsv-postgres\n")
        self.list = os.path.join(self.d, "exported_urns.txt")
        open(self.list, "w").write("urn:cts:greekLit:tlg0001.tlg001.kit-eng1\nurn:cts:greekLit:tlg0002.tlg001.kit-eng1\n")

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_script(self, *args, **env):
        e = {**os.environ, "PATH": self.bin + os.pathsep + os.environ["PATH"], "DOCKER_LOG": self.log, "STUB_PS_FILE": self.ps, **env}
        return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True, env=e, timeout=60)

    def calls(self):
        return [l.split() for l in open(self.log).read().splitlines()] if os.path.exists(self.log) else []

    def test_launches_the_side_containers_on_the_viewers_image_volumes_network_and_environment(self):
        r = self.run_script("kit-eng1", "/sv-data/pdf/oga-low", self.list)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 container(s) building /sv-data/pdf/oga-low beside scaife-viewer (label kit-eng1, 2 listed URNs, list /sv-data/pdf/oga-low-urns.txt)", r.stdout)
        runs = [c for c in self.calls() if c[0] == "run"]
        self.assertEqual(len(runs), 4)
        self.assertEqual([c[c.index("--name") + 1] for c in runs], [f"pdf-backlog-{n}" for n in (1, 2, 3, 4)])
        for c in runs:
            self.assertEqual(c[1:3], ["-d", "--rm"])
            self.assertEqual(c[c.index("-u") + 1], "scaife")
            self.assertEqual(c[c.index("--volumes-from") + 1], "scaife-viewer")
            self.assertEqual(c[c.index("--network") + 1], "deploy_default")
            self.assertEqual(c[c.index("--env-file") + 2], "deploy-scaife-viewer")       # the image, right after the env file
            self.assertEqual(c[-12:], ["python", "manage.py", "build_pdfs", "--all-kit", "--label", "kit-eng1", "--exact", "--urns", "/sv-data/pdf/oga-low-urns.txt",
                                       "--update", "--out", "/sv-data/pdf/oga-low"])
        self.assertEqual(open(self.log + ".env").read(), "A=1\nDATABASE_URL=postgres://x\n")   # the viewer's environment, read from the container
        self.assertFalse(os.path.exists([c[c.index("--env-file") + 1] for c in runs][0]))     # and the file is gone once they start
        cps = [c for c in self.calls() if c[0] == "cp"]
        self.assertEqual(cps, [["cp", self.list, "scaife-viewer:/sv-data/pdf/oga-low-urns.txt"]])   # the list goes into the volume first
        self.assertLess(self.calls().index(cps[0]), self.calls().index(runs[0]))

    def test_the_number_of_containers_and_the_viewer_container_are_settable(self):
        open(self.ps, "w").write("my-viewer\n")
        r = self.run_script("kit-eng1-high", "/sv-data/pdf/oga-high", self.list, PDF_BACKLOG_CONTAINERS="2", SCAIFE_CONTAINER="my-viewer")
        self.assertEqual(r.returncode, 0, r.stderr)
        runs = [c for c in self.calls() if c[0] == "run"]
        self.assertEqual([c[c.index("--name") + 1] for c in runs], ["pdf-backlog-1", "pdf-backlog-2"])
        self.assertTrue(all(c[c.index("--volumes-from") + 1] == "my-viewer" for c in runs))

    def test_a_launch_while_backlog_containers_run_adds_nothing(self):
        open(self.ps, "w").write("scaife-viewer\npdf-backlog-2\npdf-backlog-1\n")
        r = self.run_script("kit-eng1", "/sv-data/pdf/oga-low", self.list)
        self.assertEqual(r.returncode, 0)
        self.assertIn("already run (pdf-backlog-2 pdf-backlog-1 ); nothing launched", r.stdout)
        self.assertFalse([c for c in self.calls() if c[0] in ("run", "cp")])

    def test_refuses_without_the_viewer_or_the_list(self):
        open(self.ps, "w").write("sv-postgres\n")
        r = self.run_script("kit-eng1", "/sv-data/pdf/oga-low", self.list)
        self.assertEqual(r.returncode, 1); self.assertIn("scaife-viewer is not running", r.stderr)
        self.assertFalse([c for c in self.calls() if c[0] == "run"])
        r = self.run_script("kit-eng1", "/sv-data/pdf/oga-low", os.path.join(self.d, "missing.txt"))
        self.assertEqual(r.returncode, 2); self.assertIn("no such list", r.stderr)
        r = self.run_script("kit-eng1")
        self.assertEqual(r.returncode, 2); self.assertIn("usage", r.stderr)

    def test_status_lists_and_wait_blocks_until_the_containers_are_gone(self):
        open(self.ps, "w").write("scaife-viewer\npdf-backlog-3\npdf-backlog-1\n")
        r = self.run_script("--status")
        self.assertEqual((r.returncode, r.stdout), (0, "pdf-backlog-3\npdf-backlog-1\n"))
        def finish():
            time.sleep(1.5); open(self.ps, "w").write("scaife-viewer\n")
        t = threading.Thread(target=finish); t.start()
        t0 = time.time()
        r = self.run_script("--wait", PDF_BACKLOG_POLL="1")
        t.join()
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("no backlog container runs", r.stdout)
        self.assertGreaterEqual(time.time() - t0, 1.0)
        self.assertGreaterEqual(len([c for c in self.calls() if c[0] == "ps"]), 2)      # it looked more than once
        open(self.ps, "w").write("pdf-backlog-1\n")
        r = self.run_script("--wait", PDF_BACKLOG_POLL="1", PDF_BACKLOG_WAIT="1")
        self.assertEqual(r.returncode, 1); self.assertIn("still running after 1 s: pdf-backlog-1", r.stderr)


if __name__ == "__main__":
    unittest.main()
