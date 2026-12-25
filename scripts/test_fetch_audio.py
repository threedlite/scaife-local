"""scripts/fetch-audio.sh: the packages it knows (--list) and where it puts them (--where), which must be the
directory bootstrap.sh mounts as /host-audio: SCAIFE_AUDIO_SOURCES, else SCAIFE_DATA_SOURCES/audio, else the
repository's data-sources/audio. Nothing is downloaded."""
import os
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def run(args, env_extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SCAIFE_")}
    env.update(env_extra)
    return subprocess.run(["bash", os.path.join(HERE, "fetch-audio.sh")] + args, cwd=ROOT, env=env, capture_output=True, text=True)


class FetchAudioTests(unittest.TestCase):
    def test_the_list_names_every_manifest_in_the_repository(self):
        r = run(["--list"], {})
        self.assertEqual(r.returncode, 0, r.stderr)
        manifests = sorted(m[:-len(".package.yaml")] for m in os.listdir(os.path.join(ROOT, "audio-manifests")) if m.endswith(".package.yaml"))
        self.assertEqual(len(manifests), 15)
        for m in manifests:
            self.assertIn(m + ".zip", r.stdout)

    def test_the_destination_follows_the_data_sources_setting_as_bootstrap_does(self):
        self.assertEqual(run(["--where"], {}).stdout.strip(), os.path.join(ROOT, "data-sources", "audio"))
        self.assertEqual(run(["--where"], {"SCAIFE_DATA_SOURCES": "/srv/ds"}).stdout.strip(), "/srv/ds/audio")
        self.assertEqual(run(["--where"], {"SCAIFE_DATA_SOURCES": "/srv/ds", "SCAIFE_AUDIO_SOURCES": "/srv/audio"}).stdout.strip(), "/srv/audio")


if __name__ == "__main__":
    unittest.main()
