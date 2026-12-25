"""scripts/publish-release.sh on a stub curl: the draft, the uploads, the size check, the publish."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "publish-release.sh")

# The stub answers by method and URL. It logs each call, writes the body the state file prescribes and prints a
# status. State: a JSON file with "release" (null = no release yet), and "upload_size" (what GitHub "stores").
CURL = r'''#!/bin/bash
out=""; method=GET; url=""
while [ $# -gt 0 ]; do case "$1" in -o) out="$2"; shift ;; -X) method="$2"; shift ;; -H|-w|--data|--data-binary) [ "$1" != -w ] && echo "$1 $2" >> "$CURL_LOG"; shift ;; -*) ;; *) url="$1" ;; esac; shift; done
echo "$method $url" >> "$CURL_LOG"
st=$(python3 - "$STATE" "$method" "$url" "$out" <<'PY'
import json, sys, re
state_path, method, url, out = sys.argv[1:5]
s = json.load(open(state_path))
def write(obj): open(out, "w").write(json.dumps(obj))
rel = s.get("release")
if method == "GET" and "/releases/tags/" in url:
    if rel is None: write({"message": "Not Found"}); print(404)
    else: write(rel); print(200)
elif method == "POST" and url.endswith("/releases"):
    rel = {"id": 7, "draft": True, "assets": [], "html_url": "https://github.com/o/r/releases/tag/t"}
    s["release"] = rel; json.dump(s, open(state_path, "w")); write(rel); print(201)
elif method == "POST" and "/assets?name=" in url:
    name = url.split("name=")[1]
    a = {"id": 100 + len(rel["assets"]), "name": name, "size": s.get("upload_size", -1), "browser_download_url": "https://github.com/o/r/releases/download/t/" + name}
    rel["assets"].append(a); json.dump(s, open(state_path, "w")); write(a); print(201)
elif method == "DELETE" and "/releases/assets/" in url:
    aid = int(url.rsplit("/", 1)[1]); rel["assets"] = [a for a in rel["assets"] if a["id"] != aid]
    json.dump(s, open(state_path, "w")); open(out, "w").write(""); print(204)
elif method == "PATCH":
    rel["draft"] = False; json.dump(s, open(state_path, "w")); write(rel); print(200)
else:
    write({"message": "stub: unexpected"}); print(500)
PY
)
printf '%s' "$st"
'''


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        with open(os.path.join(self.bin, "curl"), "w") as fh:
            fh.write(CURL)
        os.chmod(os.path.join(self.bin, "curl"), 0o755)
        self.log = os.path.join(self.d, "curl.log"); self.state = os.path.join(self.d, "state.json")
        self.f1 = os.path.join(self.d, "set.tar.gz"); self.f2 = os.path.join(self.d, "set.tar.gz.sha256")
        with open(self.f1, "wb") as fh: fh.write(b"x" * 1000)
        with open(self.f2, "w") as fh: fh.write("abc  set.tar.gz\n")

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_it(self, *args, release=None, upload_size=None, token="t0k", replace=False):
        with open(self.state, "w") as fh:
            json.dump({"release": release, "upload_size": upload_size}, fh)
        env = dict(os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"], CURL_LOG=self.log, STATE=self.state,
                   RELEASE_REPO="o/r", RELEASE_TARGET="main", GITHUB_API="https://api", GITHUB_UPLOADS="https://up")
        if token is None: env.pop("GITHUB_TOKEN", None); env["HOME"] = self.d    # no stored git login either
        else: env["GITHUB_TOKEN"] = token
        cmd = ["bash", SCRIPT] + (["--replace"] if replace else []) + list(args)
        return subprocess.run(cmd, env=env, capture_output=True, text=True)

    def calls(self):
        return [l for l in open(self.log).read().splitlines() if not l.startswith("-")]

    def test_a_short_upload_stops_the_run_before_the_publish(self):
        """GitHub reports every asset at 1000 bytes here; the second file is 16, so its upload is a mismatch."""
        r = self.run_it("v1", "Set v1", self.f1, self.f2, upload_size=1000)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("GitHub holds 1000 bytes of set.tar.gz.sha256, the file has 16", r.stderr)
        self.assertNotIn("PATCH", " ".join(self.calls()))          # not published after a failed check

    def test_single_file_end_to_end(self):
        r = self.run_it("v1", "Set v1", self.f1, upload_size=1000)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = self.calls()
        self.assertEqual(c[0], "GET https://api/repos/o/r/releases/tags/v1")
        self.assertEqual(c[1], "POST https://api/repos/o/r/releases")
        self.assertEqual(c[2], "POST https://up/repos/o/r/releases/7/assets?name=set.tar.gz")
        self.assertEqual(c[3], "PATCH https://api/repos/o/r/releases/7")
        self.assertIn("ok: https://github.com/o/r/releases/download/t/set.tar.gz", r.stdout)
        self.assertIn("published:", r.stdout)
        log = open(self.log).read()
        self.assertIn("Authorization: Bearer t0k", log)
        self.assertIn('"draft": true', log)                         # created as a draft
        self.assertIn('"target_commitish": "main"', log)

    def test_existing_published_release_gets_the_asset_without_a_publish(self):
        rel = {"id": 9, "draft": False, "assets": [], "html_url": "u"}
        r = self.run_it("v1", "Set v1", self.f1, release=rel, upload_size=1000)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("POST https://api/repos/o/r/releases", self.calls())
        self.assertNotIn("PATCH", " ".join(self.calls()))
        self.assertIn("already published", r.stdout)

    def test_same_name_refused_unless_replace(self):
        rel = {"id": 9, "draft": True, "assets": [{"id": 55, "name": "set.tar.gz", "size": 3}], "html_url": "u"}
        r = self.run_it("v1", "Set v1", self.f1, release=rel, upload_size=1000)
        self.assertEqual(r.returncode, 1)
        self.assertIn("already has an asset named set.tar.gz; pass --replace", r.stderr)
        self.assertNotIn("POST https://up", " ".join(self.calls()))
        r = self.run_it("v1", "Set v1", self.f1, release=rel, upload_size=1000, replace=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = self.calls()
        self.assertIn("DELETE https://api/repos/o/r/releases/assets/55", c)
        self.assertLess(c.index("DELETE https://api/repos/o/r/releases/assets/55"), c.index("POST https://up/repos/o/r/releases/9/assets?name=set.tar.gz"))

    def test_no_token_and_usage(self):
        r = self.run_it("v1", "Set v1", self.f1, token=None)
        self.assertEqual(r.returncode, 2); self.assertIn("no token", r.stderr); self.assertIn("settings/tokens", r.stderr)
        r = self.run_it("v1", "Set v1", token="t")
        self.assertEqual(r.returncode, 2); self.assertIn("usage:", r.stderr)
        r = self.run_it("v1", "Set v1", os.path.join(self.d, "missing"), token="t")
        self.assertEqual(r.returncode, 2); self.assertIn("is not a file", r.stderr)


if __name__ == "__main__":
    unittest.main()
