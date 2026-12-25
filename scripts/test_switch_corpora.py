"""scripts/switch-corpora.sh on a stub docker and curl: what it writes for the front door, when it refuses, how it waits.

Run from the repo root:  python3 -m unittest scripts/test_switch_corpora.py
"""
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))

DOCKER = r'''#!/bin/bash
# a stub docker: logs every call; `ps` prints the names in $STUB_PS_FILE; `exec <c> curl` fails for the container named in $STUB_DOWN
echo "$*" >> "$DOCKER_LOG"
case "$1" in
  ps) cat "$STUB_PS_FILE" ;;
  exec) [ "$3" = curl ] && [ "$2" = "${STUB_DOWN:-}" ] && exit 22
        [ "$3" = nginx ] && [ "$4" = -t ] && [ -n "${STUB_NGINX_REFUSES:-}" ] && exit 1 ;;
esac
exit 0
'''
# a stub curl: the front door's status JSON names the set in $STUB_FRONT_FILE (the switch folder's own `served` file unless a test pins another)
CURL = '#!/bin/bash\necho "$*" >> "$CURL_LOG"\nprintf \'{"served": "%s", "pending": false}\' "$(cat "$STUB_FRONT_FILE" 2>/dev/null)"\n'
SG = '#!/bin/bash\n# a stub sg: runs the command as the caller\nexec bash -c "$3"\n'


class SwitchCorporaTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "scripts"))
        shutil.copy(os.path.join(HERE, "switch-corpora.sh"), os.path.join(self.d, "scripts", "switch-corpora.sh"))
        self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        for name, body in (("docker", DOCKER), ("curl", CURL), ("sg", SG)):
            p = os.path.join(self.bin, name)
            open(p, "w").write(body); os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        self.switch = os.path.join(self.d, "switch"); os.makedirs(self.switch)
        open(os.path.join(self.switch, "available"), "w").write("clones oga\n")
        self.log = os.path.join(self.d, "docker.log"); self.ps = os.path.join(self.d, "ps.txt"); self.curl_log = os.path.join(self.d, "curl.log")
        open(self.ps, "w").write("scaife-front\nscaife-viewer\nscaife-viewer-oga\nsv-postgres\n")

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_switch(self, target, **env_extra):
        env = dict(os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"], DOCKER_LOG=self.log, STUB_PS_FILE=self.ps, CURL_LOG=self.curl_log,
                   SWITCH_DIR=self.switch, STUB_FRONT_FILE=os.path.join(self.switch, "served"), SWITCH_TIMEOUT="3")
        env.update(env_extra)
        return subprocess.run(["bash", "scripts/switch-corpora.sh", target], cwd=self.d, env=env, capture_output=True, text=True)

    def read(self, name):
        p = os.path.join(self.switch, name)
        return open(p).read() if os.path.exists(p) else None

    def calls(self):
        return open(self.log).read().splitlines() if os.path.exists(self.log) else []

    def test_a_switch_rewrites_the_front_doors_target_counts_itself_and_reloads_nginx(self):
        r = self.run_switch("oga")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("served.conf"), "set $served scaife-viewer-oga:8000;\n")
        self.assertEqual((self.read("served"), self.read("generation")), ("oga\n", "1\n"))
        self.assertIn("exec scaife-viewer-oga curl -fs -o /dev/null http://localhost:8000/", self.calls())   # the target answers before the door moves
        self.assertIn("exec scaife-front nginx -t", self.calls()); self.assertIn("exec scaife-front nginx -s reload", self.calls())
        self.assertIn("the front door serves the oga set (switch 1)", r.stdout)
        self.assertIn("http://localhost:8000/corpora/status/", open(self.curl_log).read())
        r = self.run_switch("clones")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read("served.conf"), "set $served scaife-viewer:8000;\n")
        self.assertEqual((self.read("served"), self.read("generation")), ("clones\n", "2\n"))

    def test_a_set_whose_viewer_is_not_running_or_not_answering_is_refused_and_nothing_changes(self):
        open(self.ps, "w").write("scaife-front\nscaife-viewer\n")
        r = self.run_switch("oga")
        self.assertEqual(r.returncode, 1)
        self.assertIn("scaife-viewer-oga) is not running", r.stderr); self.assertIn("sets available: clones oga", r.stderr)
        self.assertIsNone(self.read("served.conf")); self.assertNotIn("exec scaife-front nginx -s reload", self.calls())
        open(self.ps, "w").write("scaife-front\nscaife-viewer\nscaife-viewer-oga\n")
        r = self.run_switch("oga", STUB_DOWN="scaife-viewer-oga")                         # running but not answering yet (a first boot)
        self.assertEqual(r.returncode, 1); self.assertIn("does not answer yet", r.stderr)
        self.assertIsNone(self.read("served.conf"))
        open(self.ps, "w").write("scaife-viewer\nscaife-viewer-oga\n")                      # no front door
        r = self.run_switch("oga")
        self.assertEqual(r.returncode, 1); self.assertIn("front door (scaife-front) is not running", r.stderr)

    def test_a_front_door_that_does_not_follow_is_put_back_after_the_timeout(self):
        self.assertEqual(self.run_switch("clones").returncode, 0)
        pinned = os.path.join(self.d, "pinned"); open(pinned, "w").write("clones\n")
        r = self.run_switch("oga", STUB_FRONT_FILE=pinned, SWITCH_TIMEOUT="2")
        self.assertEqual(r.returncode, 1); self.assertIn("did not report the oga set within 2 s; it is back on the set it served (clones)", r.stderr)
        self.assertEqual((self.read("served.conf"), self.read("served")), ("set $served scaife-viewer:8000;\n", "clones\n"))   # the record follows the door
        self.assertEqual(self.calls().count("exec scaife-front nginx -s reload"), 3)        # the third puts the door back
        self.assertEqual(self.read("generation"), "2\n")                                   # a browser's library cache is dropped either way

    def test_the_front_doors_port_is_the_one_the_stack_publishes(self):
        self.run_switch("oga", SCAIFE_VIEWER_PORT="8080")
        self.assertIn("http://localhost:8080/corpora/status/", open(self.curl_log).read())

    def test_a_file_nginx_refuses_leaves_the_door_and_its_record_as_they_were(self):
        self.assertEqual(self.run_switch("clones").returncode, 0)
        r = self.run_switch("oga", STUB_NGINX_REFUSES="1")
        self.assertEqual(r.returncode, 1); self.assertIn("nginx refuses the new front-door file", r.stderr)
        self.assertEqual(self.read("served.conf"), "set $served scaife-viewer:8000;\n")        # the include nginx still holds names the old viewer
        self.assertEqual((self.read("served"), self.read("generation")), ("clones\n", "1\n"))
        self.assertEqual(self.calls().count("exec scaife-front nginx -s reload"), 1)        # no reload of a refused file
        r = self.run_switch("oga", STUB_NGINX_REFUSES="1", SWITCH_DIR=os.path.join(self.d, "fresh"))   # nothing recorded before: nothing left behind
        self.assertFalse(os.path.exists(os.path.join(self.d, "fresh", "served.conf")))

    def test_a_wrong_set_name_is_refused(self):
        r = self.run_switch("other")
        self.assertEqual(r.returncode, 2); self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
