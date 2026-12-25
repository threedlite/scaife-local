"""scripts/switch-agent.sh: a request is handled once, a bad set, a failed or an interrupted switch is reported,
a stale pid file does not keep an agent from starting."""
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class SwitchAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "scripts"))
        shutil.copy(os.path.join(HERE, "switch-agent.sh"), os.path.join(self.tmp, "scripts", "switch-agent.sh"))
        self.d = os.path.join(self.tmp, "switch")
        self.stub = os.path.join(self.tmp, "switch-stub.sh")
        with open(self.stub, "w") as f:                       # records the set it was asked for
            f.write('#!/bin/bash\necho "$1" >> "$(dirname "$0")/switched"\n[ "$1" != fail ]\n')
        os.chmod(self.stub, 0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def once(self):
        env = dict(os.environ, SWITCH_DIR=self.d, SWITCH_CMD=self.stub)
        r = subprocess.run(["bash", "scripts/switch-agent.sh", "--once"], cwd=self.tmp, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def request(self, text):
        os.makedirs(self.d, exist_ok=True)
        with open(os.path.join(self.d, "request"), "w") as f:
            f.write(text)

    def status(self):
        return dict(l.split("=", 1) for l in open(os.path.join(self.d, "status")).read().splitlines())

    def switched(self):
        p = os.path.join(self.tmp, "switched")
        return open(p).read().split() if os.path.exists(p) else []

    def test_a_request_is_served_once_and_the_heartbeat_touched(self):
        self.request("oga 3\n")
        out = self.once()
        self.assertEqual(self.switched(), ["oga"])
        s = self.status(); self.assertEqual((s["state"], s["set"], s["serial"]), ("served", "oga", "3")); self.assertIn("served", out)
        self.assertTrue(os.path.exists(os.path.join(self.d, "heartbeat")))
        self.once()                                                                     # the same serial again: nothing
        self.assertEqual(self.switched(), ["oga"])
        self.request("clones 4\n"); self.once()                                         # a new serial: handled
        self.assertEqual(self.switched(), ["oga", "clones"])
        self.assertEqual(self.status()["set"], "clones")

    def test_a_bad_set_or_a_failed_switch_is_reported(self):
        self.request("other 1\n"); self.once()
        self.assertEqual(self.status()["state"], "failed"); self.assertIn("no such corpus set", self.status()["message"]); self.assertEqual(self.switched(), [])
        self.request("garbage\n"); self.once()                                          # no serial: ignored
        self.assertEqual(self.status()["serial"], "1")
        with open(self.stub, "w") as f:                                                 # the switch command fails
            f.write('#!/bin/bash\nexit 1\n')
        self.request("clones 2\n"); self.once()
        self.assertEqual(self.status()["state"], "failed"); self.assertIn("its viewer is not running or did not answer", self.status()["message"])

    def test_a_switch_the_last_agent_did_not_finish_is_reported_as_failed(self):
        self.request("oga 5\n")
        os.makedirs(self.d, exist_ok=True)
        with open(os.path.join(self.d, "handled"), "w") as f:
            f.write("5\n")
        with open(os.path.join(self.d, "status"), "w") as f:
            f.write("state=switching\nset=oga\nserial=5\nmessage=moving the front door to the oga set\ntime=2026-12-24 05:00:00\n")
        out = self.once()
        s = self.status()
        self.assertEqual((s["state"], s["set"], s["serial"]), ("failed", "oga", "5")); self.assertIn("interrupted", s["message"]); self.assertIn("interrupted", out)
        self.assertEqual(self.switched(), [])                                            # not run again on its own: the reader asks again

    def test_a_pid_file_of_a_process_that_is_not_an_agent_does_not_block_the_start(self):
        os.makedirs(self.d, exist_ok=True)
        with open(os.path.join(self.d, "agent.pid"), "w") as f:
            f.write("%d\n" % os.getpid())                                                # alive, but this test, not an agent
        env = dict(os.environ, SWITCH_DIR=self.d, SWITCH_CMD=self.stub, SWITCH_AGENT_POLL="1")
        p = subprocess.Popen(["bash", "scripts/switch-agent.sh"], cwd=self.tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(50):
                if open(os.path.join(self.d, "agent.pid")).read().strip() == str(p.pid):
                    break
                time.sleep(0.1)
            self.assertEqual(open(os.path.join(self.d, "agent.pid")).read().strip(), str(p.pid))   # it took the folder over
            r = subprocess.run(["bash", "scripts/switch-agent.sh"], cwd=self.tmp, env=env, capture_output=True, text=True)
            self.assertIn("already running (pid %d)" % p.pid, r.stdout)                 # a real agent's pid does block a second one
        finally:
            p.send_signal(signal.SIGTERM); out = p.communicate(timeout=5)[0]
        self.assertIn("watching", out); self.assertNotIn("already running", out)


if __name__ == "__main__":
    unittest.main()
