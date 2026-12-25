"""`--urn-prefix` indexes one edition, work, text group or namespace (local change).

Upstream's `Indexer.prepare_passages` raises NotImplementedError for any prefix.
The local change selects the texts at or below the prefix, matched at URN
component boundaries, and `DirectPusher.delete_under` removes the passages
already indexed under it before the new ones are pushed (README, section 8).
"""
from unittest import mock

from django.test import SimpleTestCase

from scaife_viewer.core.indexer import DirectPusher, Indexer


class _Text:
    def __init__(self, urn):
        self.urn = urn


class _Work:
    def __init__(self, urns):
        self._t = [_Text(u) for u in urns]

    def texts(self):
        return self._t


class _Group:
    def __init__(self, *works):
        self._w = works

    def works(self):
        return self._w


class _Inventory:
    def __init__(self, *groups):
        self._g = groups

    def text_groups(self):
        return self._g


URNS = [
    "urn:cts:greekLit:tlg0562.tlg001.perseus-grc2",
    "urn:cts:greekLit:tlg0562.tlg001.kit-eng1",
    "urn:cts:greekLit:tlg0562.tlg001.kit-eng1-high",
    "urn:cts:greekLit:tlg0562.tlg002.perseus-grc2",
    "urn:cts:latinLit:phi0474.phi001.perseus-lat2",
]


class UrnPrefixTests(SimpleTestCase):
    def texts_under(self, prefix):
        inv = _Inventory(_Group(_Work(URNS[:3]), _Work(URNS[3:4])), _Group(_Work(URNS[4:])))
        indexer = Indexer(pusher=None, morphology_path="", urn_prefix=prefix)
        with mock.patch("scaife_viewer.core.indexer.cts.text_inventory", return_value=inv):
            return [t.urn for t in indexer.texts(prefix)]

    def test_no_prefix_selects_everything(self):
        self.assertEqual(self.texts_under(None), URNS)

    def test_version_prefix_selects_that_edition_only(self):
        self.assertEqual(self.texts_under("urn:cts:greekLit:tlg0562.tlg001.kit-eng1"),
                         ["urn:cts:greekLit:tlg0562.tlg001.kit-eng1"])

    def test_work_group_and_namespace_prefixes(self):
        self.assertEqual(self.texts_under("urn:cts:greekLit:tlg0562.tlg001"), URNS[:3])
        self.assertEqual(self.texts_under("urn:cts:greekLit:tlg0562"), URNS[:4])
        self.assertEqual(self.texts_under("urn:cts:latinLit"), URNS[4:])

    def test_prepare_passages_accepts_a_prefix(self):
        indexer = Indexer(pusher=None, morphology_path="")
        with mock.patch.object(Indexer, "texts", return_value=iter([_Text(URNS[1])])) as texts, \
             mock.patch.object(Indexer, "passages_from_text", return_value=["p1", "p2"]):
            self.assertEqual(indexer.prepare_passages("urn:cts:greekLit:tlg0562.tlg001.kit-eng1"), ["p1", "p2"])
        texts.assert_called_once_with("urn:cts:greekLit:tlg0562.tlg001.kit-eng1")

    def test_delete_under_queries_the_passages_of_the_prefix(self):
        pusher = DirectPusher.__new__(DirectPusher)
        pusher.index_name = "scaife-viewer"
        pusher._es = mock.Mock()
        pusher._es.delete_by_query.return_value = {"deleted": 577}
        self.assertEqual(pusher.delete_under("urn:cts:greekLit:tlg0562.tlg001.kit-eng1"), 577)
        body = pusher._es.delete_by_query.call_args.kwargs["body"]
        prefixes = [c["prefix"]["urn"] for c in body["query"]["bool"]["should"]]
        self.assertEqual(prefixes, ["urn:cts:greekLit:tlg0562.tlg001.kit-eng1:",
                                    "urn:cts:greekLit:tlg0562.tlg001.kit-eng1."])

    def test_index_deletes_under_the_prefix_before_pushing(self):
        pusher = mock.Mock(spec=["delete_under", "push", "finalize"])
        pusher.delete_under.return_value = 3
        indexer = Indexer(pusher, morphology_path="", urn_prefix="urn:cts:greekLit:tlg0562.tlg001.kit-eng1")
        with mock.patch("scaife_viewer.core.indexer.cts.TextInventory"), \
             mock.patch.object(Indexer, "prepare_passages", return_value=[]), \
             mock.patch("scaife_viewer.core.indexer.dask.bag.from_sequence") as bag, \
             mock.patch("builtins.print"):
            bag.return_value.map_partitions.return_value.compute.return_value = []
            indexer.index()
        pusher.delete_under.assert_called_once_with("urn:cts:greekLit:tlg0562.tlg001.kit-eng1")

    def test_dry_run_deletes_nothing(self):
        pusher = mock.Mock(spec=["delete_under", "push", "finalize"])
        indexer = Indexer(pusher, morphology_path="", urn_prefix="urn:cts:greekLit:tlg0562", dry_run=True)
        with mock.patch("scaife_viewer.core.indexer.cts.TextInventory"), \
             mock.patch.object(Indexer, "prepare_passages", return_value=[]), \
             mock.patch("scaife_viewer.core.indexer.dask.bag.from_sequence") as bag, \
             mock.patch("builtins.print"):
            bag.return_value.map_partitions.return_value.compute.return_value = []
            indexer.index()
        pusher.delete_under.assert_not_called()
