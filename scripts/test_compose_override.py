"""The local compose override passes both viewers what the settings read from the stack.

sv_pdl/settings.py decides the accepted host names from SCAIFE_BIND and SV_ALLOWED_HOSTS,
so both viewer services must carry them (a bind on the LAN with the variable missing in the
container would leave every request from another machine a 400). Run from the repo root:
python3 -m unittest scripts/test_compose_override.py"""
import os
import unittest

try:
    import yaml
except ImportError:  # macOS's python3 has no PyYAML; Linux distributions usually do
    raise unittest.SkipTest("PyYAML is not installed (python3 -m pip install pyyaml); the compose override is not checked")

HERE = os.path.dirname(os.path.abspath(__file__))
OVERRIDE = os.path.join(
    HERE, "..", "scaife", "scaife-viewer-2026-08-10-001", "deploy", "docker-compose.override.local.yml"
)


class Loader(yaml.SafeLoader):
    """SafeLoader that accepts compose's own tags (`ports: !override`) as plain values."""


def _tagged(loader, suffix, node):
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    return loader.construct_scalar(node)


Loader.add_multi_constructor("!", _tagged)


def load():
    with open(OVERRIDE) as f:
        return yaml.load(f, Loader=Loader)


class ComposeOverrideTests(unittest.TestCase):
    def setUp(self):
        self.services = load()["services"]

    def test_both_viewers_carry_the_host_variables(self):
        for name in ("scaife-viewer", "scaife-viewer-oga"):
            env = self.services[name]["environment"]
            with self.subTest(service=name):
                self.assertEqual(env.get("SCAIFE_BIND"), "${SCAIFE_BIND:-127.0.0.1}")
                self.assertEqual(env.get("SV_ALLOWED_HOSTS"), "${SV_ALLOWED_HOSTS:-}")

    def test_the_viewers_themselves_stay_on_loopback(self):
        """Only the front door follows SCAIFE_BIND; 8001 and 8002 are loopback whatever it says."""
        for name in ("scaife-viewer", "scaife-viewer-oga"):
            for port in self.services[name]["ports"]:
                with self.subTest(service=name, port=port):
                    self.assertTrue(str(port).startswith("127.0.0.1:"), port)
        front = [p for p in self.services["scaife-front"]["ports"]]
        self.assertTrue(any("${SCAIFE_BIND:-127.0.0.1}" in str(p) for p in front), front)


if __name__ == "__main__":
    unittest.main()
