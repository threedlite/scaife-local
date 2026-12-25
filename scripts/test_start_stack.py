"""scripts/start-stack.sh: the bootstrap it launches (START_DRY_RUN prints the command and stops)."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def run(tmp, args, env_extra):
    """A copy of the script in a bare repository tree `tmp`, with a stub pdf-backlog.sh reporting no containers."""
    os.makedirs(os.path.join(tmp, "scripts"), exist_ok=True)
    shutil.copy(os.path.join(HERE, "start-stack.sh"), os.path.join(tmp, "scripts", "start-stack.sh"))
    with open(os.path.join(tmp, "scripts", "pdf-backlog.sh"), "w") as f:
        f.write("#!/bin/bash\nexit 0\n")
    env = {k: v for k, v in os.environ.items() if k != "SCAIFE_DATA_SOURCES"}
    env.update(env_extra, START_DRY_RUN="1")
    return subprocess.run(["bash", "scripts/start-stack.sh"] + args, cwd=tmp, env=env, capture_output=True, text=True)


class StartStackTests(unittest.TestCase):
    def test_the_set_and_the_data_sources_are_passed_to_the_bootstrap(self):
        tmp = tempfile.mkdtemp()
        try:
            r = run(tmp, ["oga"], {"SCAIFE_DATA_SOURCES": "/srv/real-data-sources"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("SCAIFE_CORPORA=oga SCAIFE_DATA_SOURCES=/srv/real-data-sources bash bootstrap.sh", r.stdout)
            self.assertIn("with the front door on the oga set with data sources /srv/real-data-sources", r.stdout)
        finally:
            shutil.rmtree(tmp)

    def test_without_a_set_the_bootstrap_keeps_the_set_served_last(self):
        tmp = tempfile.mkdtemp()
        try:
            r = run(tmp, [], {})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("SCAIFE_CORPORA= SCAIFE_DATA_SOURCES= bash bootstrap.sh", r.stdout)
            self.assertNotIn("front door on the", r.stdout)
            self.assertIn("with data sources " + os.path.realpath(tmp) + "/data-sources", r.stdout.replace(tmp, os.path.realpath(tmp)))
        finally:
            shutil.rmtree(tmp)

    def test_the_front_door_counts_as_up_whether_compose_started_it_or_left_it_running(self):
        """The readiness rule the wait loop greps for, against compose's two phrasings (a container (re)created, one left as it was)."""
        rule = next(l for l in open(os.path.join(HERE, "start-stack.sh")) if l.startswith("until grep -q"))
        pattern = rule.split('grep -q "')[1].split('"')[0]
        for line in (" Container scaife-front  Started\n", " Container scaife-front Running \n"):
            self.assertEqual(subprocess.run(["grep", "-q", pattern], input=line, text=True).returncode, 0, line)
        self.assertEqual(subprocess.run(["grep", "-q", pattern], input=" Container scaife-front Creating \n", text=True).returncode, 1)

    def test_an_error_of_the_bootstrap_or_of_compose_ends_the_wait_but_a_containers_line_does_not(self):
        rule = next(l for l in open(os.path.join(HERE, "start-stack.sh")) if l.lstrip().startswith("if grep -qE"))
        pattern = rule.split('grep -qE "')[1].split('"')[0]
        for line in ("ERROR: SCAIFE_CORPORA=oga but /x does not hold the set\n", "Error response from daemon: driver failed programming\n"):
            self.assertEqual(subprocess.run(["grep", "-qE", pattern], input=line, text=True).returncode, 0, line)
        for line in ("scaife-viewer  | ERROR: something in a container\n", " Container scaife-front Running\n"):
            self.assertEqual(subprocess.run(["grep", "-qE", pattern], input=line, text=True).returncode, 1, line)

    def test_the_front_door_is_awaited_on_the_port_the_stack_publishes(self):
        tmp = tempfile.mkdtemp()
        try:
            self.assertIn("waiting for http://localhost:8000, at most 14400 s", run(tmp, [], {}).stdout)
            self.assertIn("waiting for http://localhost:8080, at most 600 s", run(tmp, [], {"SCAIFE_VIEWER_PORT": "8080", "START_TIMEOUT": "600"}).stdout)
        finally:
            shutil.rmtree(tmp)

    def test_a_wrong_set_name_is_refused(self):
        tmp = tempfile.mkdtemp()
        try:
            r = run(tmp, ["other"], {})
            self.assertEqual(r.returncode, 2)
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
