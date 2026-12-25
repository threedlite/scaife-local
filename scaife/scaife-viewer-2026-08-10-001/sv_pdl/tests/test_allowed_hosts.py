"""The host names the viewer answers for follow the address the stack is published on.

Django refuses a request whose Host header is not allowed with a 400. The stack bound to
the LAN (SCAIFE_BIND=0.0.0.0) is reached by the machine's name or address, which the
settings cannot know, so every host is accepted then; on loopback only the local names
are. SV_ALLOWED_HOSTS adds names (a reverse proxy of the operator's own)."""
from django.test import SimpleTestCase

from sv_pdl.settings import allowed_hosts

BASE = ["127.0.0.1", "localhost"]


class AllowedHostsTests(SimpleTestCase):
    def test_loopback_keeps_the_local_names_only(self):
        for bind in ("127.0.0.1", "localhost", "::1", "", " 127.0.0.1 "):
            with self.subTest(bind=bind):
                self.assertEqual(allowed_hosts(BASE, bind, ""), BASE)

    def test_a_lan_bind_accepts_every_host(self):
        for bind in ("0.0.0.0", "192.168.1.20", "::"):
            with self.subTest(bind=bind):
                self.assertEqual(allowed_hosts(BASE, bind, ""), BASE + ["*"])

    def test_extra_names_are_added_and_blanks_dropped(self):
        self.assertEqual(
            allowed_hosts(BASE, "127.0.0.1", "greek.example.edu, ,10.0.0.5"),
            BASE + ["greek.example.edu", "10.0.0.5"],
        )
        self.assertEqual(allowed_hosts(BASE, "127.0.0.1", ","), BASE)

    def test_the_base_list_is_not_changed(self):
        base = list(BASE)
        allowed_hosts(base, "0.0.0.0", "x")
        self.assertEqual(base, BASE)
