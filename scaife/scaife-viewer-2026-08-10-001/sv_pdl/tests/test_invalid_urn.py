"""A request whose URN is not a CTS URN answers 404, never 500.

MyCapytain refuses such a string with ValueError ("URN is empty") or IndexError. The core's
URN class (cts/reference.py) turns that into cts.InvalidURN, and InvalidURNMiddleware turns
an InvalidURN no view caught into a 404. Before, /reader/garbage/, /library/passage/garbage/json/,
the CTS API and the vector view were all 500s."""
from django.test import TestCase

from scaife_viewer.core import cts


class URNParsingTests(TestCase):
    def test_not_a_urn_raises_invalid_urn(self):
        for bad in ("garbage", "", "urn:cts", "no colons here"):
            with self.subTest(bad=bad):
                with self.assertRaises(cts.InvalidURN):
                    cts.URN(bad)

    def test_a_urn_parses_and_hashes(self):
        urn = cts.URN("urn:cts:greekLit:tlg0012.tlg001.perseus-grc2:1.1")
        self.assertEqual(str(urn), "urn:cts:greekLit:tlg0012.tlg001.perseus-grc2:1.1")
        self.assertEqual(hash(urn), hash(str(urn)))

    def test_passage_lookup_raises_invalid_urn(self):
        with self.assertRaises(cts.InvalidURN):
            cts.passage("garbage")


class NotAURNRouteTests(TestCase):
    ROUTES = (
        "/reader/garbage/",
        "/library/passage/garbage/json/",
        "/library/passage/garbage/text/",
        "/library/passage/garbage/xml/",
        "/library/garbage/cts-api-xml/",
        "/library/garbage/cts-api-xml/reffs/",
        "/library/vector/garbage/",
    )

    def test_every_route_answers_404(self):
        for route in self.ROUTES:
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 404)
