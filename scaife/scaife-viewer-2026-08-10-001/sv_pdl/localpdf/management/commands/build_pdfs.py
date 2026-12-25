"""Warm the PDF cache: every kit translation with its source edition (`--all-kit`, narrowed with
`--label PREFIX` to the translations whose version label starts so, default `kit-`), or one pair
(`--urn LEFT --with RIGHT`). Optional; the viewer builds on demand without it. A translation's
source edition is the one its TEI header names as digital source, else the work's first edition.
With `--out DIR` the built PDFs are also collected into DIR under readable names with an index, a
failure list and a README (sv_pdl.localpdf.collect): the set to hand over to readers. `--exact`
takes the label as the whole version label (`kit-eng1` without `kit-eng1-high`); `--urns FILE` (or
`-` for stdin) keeps only the translations whose URN is listed there, one per line, so a queue can
hand over exactly the editions it made; `--update` keeps what DIR already holds that is newer than
its texts, builds only the rest and removes what no longer belongs (with `--urns`, only a PDF of a
pair the library no longer holds: a book another build made from a newer list stays), so the command can run after
every export (the translate_kit's queue does) and the set grows as the translations land; `--budget
SECONDS` starts no new build after that long, deferring the rest to the next run, so a refresh inside
a translation queue never holds it for long."""
import sys

from django.core.management.base import BaseCommand, CommandError

from scaife_viewer.core import cts

from sv_pdl.localpdf import build, collect, document, header


class Command(BaseCommand):
    help = "Build facing-page PDFs into the cache (sv_pdl.localpdf)."

    def add_arguments(self, parser):
        parser.add_argument("--all-kit", action="store_true", help="every translation whose version label starts with kit-, with its source edition")
        parser.add_argument("--urn", help="left edition URN (version level)")
        parser.add_argument("--with", dest="right", help="right edition URN (version level)")
        parser.add_argument("--label", default="kit-", help="--all-kit: only translations whose version label starts with this (default kit-)")
        parser.add_argument("--out", help="also copy every built PDF into this directory with INDEX.csv, FAILED.txt and README.md")
        parser.add_argument("--exact", action="store_true", help="--label is the whole version label, not a prefix")
        parser.add_argument("--urns", help="--all-kit: only translations whose URN is listed in this file (- for stdin), one per line")
        parser.add_argument("--update", action="store_true", help="--out: keep the PDFs there that are newer than their texts; build the rest")
        parser.add_argument("--budget", type=float, help="--out: seconds after which no new build starts; the rest is deferred to the next run")

    def handle(self, *args, **opts):
        pairs, known = [], []        # the pairs to build; with --urns, the library's other pairs of the label (never removed from DIR)
        if opts["all_kit"]:
            only = None
            if opts["urns"]:
                with (sys.stdin if opts["urns"] == "-" else open(opts["urns"], encoding="utf-8")) as f:
                    only = {line.strip() for line in f if line.strip()}
            for tg in cts.text_inventory().text_groups():
                for work in tg.works():
                    texts = list(work.texts())
                    editions = [t for t in texts if t.kind == "edition"]
                    for t in texts:
                        if t.kind != "translation" or not collect.label_matches(opts["label"], document.version_label(t), opts["exact"]):
                            continue
                        for left in collect.editions_for(header.read(t.metadata.path), editions):   # one book per source edition the header names
                            (pairs if only is None or str(t.urn) in only else known).append((left, t))
        elif opts["urn"]:
            left = document.text_for(opts["urn"])
            right = document.text_for(opts["right"]) if opts["right"] else None
            pairs.append((left, right))
        else:
            raise CommandError("give --all-kit or --urn LEFT [--with RIGHT]")
        if opts["out"]:
            n = collect.collect(pairs, opts["out"], log=self.stdout.write, err=self.stderr.write,
                                label=opts["label"] if opts["all_kit"] else "", update=opts["update"], budget=opts["budget"],
                                known=known if opts["all_kit"] and opts["urns"] else None)
            self.stdout.write(f"collected into {opts['out']}: {n['built']} built, {n['failed']} failed, {n['skipped']} skipped, "
                              f"{n['kept']} kept, {n['removed']} removed, {n['deferred']} deferred")
            return
        for left, right in pairs:
            try:
                report = build.build(left, right)
            except Exception as e:
                self.stderr.write(f"{left.urn} + {right.urn if right else '-'}: failed: {e}")
                continue
            if report is None:
                self.stdout.write(f"{left.urn} + {right.urn if right else '-'}: another build holds it")
            else:
                self.stdout.write(f"{left.urn} + {right.urn if right else '-'}: {report.get('pages')} pages, {report.get('units')} units, {report.get('seconds')} s")
