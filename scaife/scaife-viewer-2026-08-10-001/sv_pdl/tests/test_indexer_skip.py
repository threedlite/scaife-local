"""The search indexer skips a passage it cannot extract instead of aborting.

Upstream re-raises any error from tokenizing a passage, which kills the whole
dask run; one bad reference (a toc node deeper than the file's citation
scheme, seen in a PTA commentary) then leaves every later passage unindexed.
The local change logs the passage and continues (README, "Search indexes the
full corpus by default").
"""
from unittest import mock

from django.test import SimpleTestCase

from scaife_viewer.core.indexer import Indexer, SortedPassage


class _Text:
    lang = "grc"


class _Passage:
    text = _Text()

    def __init__(self, ok):
        self.ok = ok

    def tokenize(self, whitespace=False):
        if not self.ok:
            raise ValueError("URN is deeper than citation scheme")
        return [{"t": "w", "w": "λόγος"}]


class _Pusher:
    def __init__(self):
        self.pushed = []

    def push(self, doc):
        self.pushed.append(doc)
        return doc

    def finalize(self, result, dry_run):
        pass


class IndexerSkipsBadPassageTests(SimpleTestCase):
    def test_bad_passage_is_logged_and_the_rest_indexed(self):
        pusher = _Pusher()
        indexer = Indexer(pusher, morphology_path="", dry_run=False)
        chunk = [
            SortedPassage(urn="urn:cts:greekLit:tg.w.v:1", sort_idx=0),
            SortedPassage(urn="urn:cts:pta:tg.w.v:bad", sort_idx=1),
            SortedPassage(urn="urn:cts:greekLit:tg.w.v:2", sort_idx=2),
        ]
        fake_passage = lambda urn: _Passage(ok="bad" not in urn)
        with mock.patch("scaife_viewer.core.indexer.cts.passage", side_effect=fake_passage), \
             mock.patch.object(Indexer, "passage_to_doc", side_effect=lambda p, i, t, s, l: {"i": i}), \
             mock.patch("raven.contrib.django.raven_compat.models.client") as sentry, \
             mock.patch("builtins.print") as printed:
            words = indexer.indexer(chunk, lemma_content=False)
        self.assertEqual([d["i"] for d in pusher.pushed], [0, 2])
        self.assertEqual(len(words), 2)
        self.assertTrue(sentry.captureException.called)
        logged = " ".join(str(c) for c in printed.call_args_list)
        self.assertIn("urn:cts:pta:tg.w.v:bad", logged)
