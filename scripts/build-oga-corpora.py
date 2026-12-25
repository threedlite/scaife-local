#!/usr/bin/env python3
"""Build the corpus set the viewer serves when SCAIFE_CORPORA=oga.

Opera Graeca Adnotata (OGA, Celano, Zenodo 10.5281/zenodo.14206061, CC BY-SA 4.0) ships the
Greek TEI it annotated as one archive, `original_Greek_files.zip`, holding a 2024 snapshot of
the three Greek corpora the viewer otherwise mounts from live clones:
`canonical-greekLit-<id>/data`, `First1KGreek-<id>/data` and `pta_data-<id>/data`, each in the
CapiTainS layout (`data/<group>/<work>/__cts__.xml` and the TEI files) the CTS resolver reads.
So the snapshot can stand in for the clones unchanged, and the texts served are then exactly
the texts OGA's token, sentence and syntax layers refer to.

This script writes a directory that looks like `data-sources/` to bootstrap.sh and the compose
override — the same corpus names, each with its `data/` — so nothing else changes:

  <out>/canonical-greekLit/data   the snapshot's files, hard-linked (copied when a link fails),
  <out>/First1KGreek/data         plus, when --translations names a source, the translate_kit's
  <out>/pta_data/data             translations overlaid from it (files named `*.kit-*.xml`),
                                  each registered in the work's `__cts__.xml` by inserting that
                                  source's `ti:translation` entry for it before `</ti:work>` (the
                                  `__cts__.xml` files are copies, never links, so the snapshot
                                  itself is never written);
  <out>/canonical-latinLit        symbolic links to the live clones, which OGA does not hold
  <out>/canonical-pdlrefwk        (the audio directory is handled by bootstrap.sh);
  <out>/kit-texts
  <out>/<corpus>/.snapshot        the snapshot directory's name, for the repo stubs;
  <out>/<corpus>/license.md, README.md   the snapshot's licence and readme files (any file at its root
                                  named licen[cs]e*, readme*, copying*, notice* or attribution*), copied,
                                  so a published set keeps each corpus's notices beside its data/;
  <out>/README.md                 a provenance note written from the report: the deposit, each
                                  corpus's snapshot and notices, the kit translations and the licence
                                  rule (every file's licence is in its own header; the set is
                                  redistributed under the same terms);
  <out>/.corpus-set.json          the report below; also the marker that lets a later run
                                  replace the directory (a directory without it is refused).

--translations is `none` (the default: the snapshot alone, as the translate_kit's OGA repo set,
which the kit's OGA queue then exports its translations into, so the set carries only what was
made from OGA's text), `clones` (borrow the live clones' kit translations, made from the clones'
text: a stand-in, not the product) or a directory shaped like data-sources
(`<dir>/<corpus>/data/...`) to copy translations from. A kit translation is overlaid only when the snapshot has its work (`__cts__.xml`
present); one whose work the snapshot lacks is counted and left out, since its Greek edition would
be missing too. Everything else that exists only in the live clone (editions added since 2024) is left out
by design: this set is the snapshot. The report prints per corpus: files linked, translations
overlaid, translations skipped, and is written to `.corpus-set.json`.

Run with `python3 -I` (the snapshot is downloaded data). An existing <out> is replaced only with
--replace, and never when it holds kit translations the overlay did not put there (the kit's own
exports into its OGA repo set): those are the product, and this script must not delete them.
"""
import argparse
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

SNAPSHOT_CORPORA = ("canonical-greekLit", "First1KGreek", "pta_data")
PASSTHROUGH_CORPORA = ("canonical-latinLit", "canonical-pdlrefwk", "kit-texts")
CTS = "__cts__.xml"
KIT_FILE = re.compile(r"\.kit-[A-Za-z0-9-]+\.xml$")
# the kit's own entries in a clone's __cts__.xml, each a well-formed element it inserted; the CTS namespace
# prefix varies between files (`ti:` in most, `cts:` in some Perseus works), so it is matched, not assumed
TRANSLATION = re.compile(r"<(\w+:)?translation\b[^>]*\burn=\"([^\"]*\.kit-[^\"]*)\"[^>]*>[\s\S]*?</\1translation>")
WORK_END = re.compile(r"</(\w+:)?work>")
MARKER = ".corpus-set.json"
NOTICE = re.compile(r"^(licen[cs]e|readme|copying|notice|attribution)(\.[A-Za-z0-9]+)?$", re.I)
OGA_DOI = "10.5281/zenodo.14206061"
SET_README = "README.md"


def find_snapshot(oga_root, name):
    """The snapshot directory of a corpus: `<name>-<id>` holding `data/`; the last by name when
    several are present."""
    hits = sorted(d for d in os.listdir(oga_root)
                  if d.startswith(name + "-") and os.path.isdir(os.path.join(oga_root, d, "data")))
    return hits[-1] if hits else None


def copy_notices(snap_dir, out_dir):
    """Copy the snapshot's licence and readme files (NOTICE, at its root) into <out>/<corpus>/, beside
    data/: a published set keeps each corpus's notices. Returns the names copied, sorted."""
    names = sorted(f for f in os.listdir(snap_dir)
                   if NOTICE.match(f) and os.path.isfile(os.path.join(snap_dir, f)))
    os.makedirs(out_dir, exist_ok=True)
    for f in names:
        shutil.copy2(os.path.join(snap_dir, f), os.path.join(out_dir, f))
    return names


def write_set_readme(out, report):
    """<out>/README.md from the build report: what the set is, where each corpus comes from, what was
    added, and the licence rule. Written by build() and refreshed by relink()."""
    lines = [
        "# A corpus set for the local Scaife viewer: the Opera Graeca Adnotata snapshot with translations",
        "",
        "This directory is served by the viewer as its `oga` corpus set (scaife-local README, \"Corpus sets\").",
        "It was written by `scripts/build-oga-corpora.py` from the Greek TEI files that *Opera Graeca Adnotata*",
        f"(Giuseppe Celano, Zenodo, DOI {OGA_DOI}, CC BY-SA 4.0) ships as `original_Greek_files`: a 2024",
        "snapshot of three corpora, each in the CapiTainS layout (`<corpus>/data/<group>/<work>/`).",
        "",
        "| corpus | source | notices kept beside `data/` |",
        "|---|---|---|",
    ]
    for name in SNAPSHOT_CORPORA:
        r = report.get("corpora", {}).get(name) or {}
        if not r.get("snapshot"):
            lines.append(f"| {name} | not in the snapshot; nothing served | |")
            continue
        notices = ", ".join(f"`{n}`" for n in r.get("notices", [])) or "none found in the snapshot"
        lines.append(f"| {name} | snapshot `{r['snapshot']}` ({r.get('files', 0)} files) | {notices} |")
    for name in PASSTHROUGH_CORPORA:
        r = report.get("corpora", {}).get(name) or {}
        if r.get("link"):
            lines.append(f"| {name} | a link (`{r['link']}`) to the live clone beside this set; not part of the snapshot | the clone's own |")
    lines += [
        "",
        "Added to the snapshot: the translate_kit's translations, TEI files named `*.kit-*.xml` beside the Greek",
        "they translate, each registered in its work's `__cts__.xml` (a copy; the snapshot's own index is not",
        "changed). Each translation's TEI header states its source edition, its licence and its quality figures.",
        "",
        "## Licence",
        "",
        "Every file carries its own licence in its TEI header, and the corpora's notice files above restate",
        "them: Creative Commons Attribution-ShareAlike 4.0 for the Perseus and First1KGreek texts, and for the",
        "Patristic Text Archive a licence per file (Attribution, Attribution-ShareAlike, or Attribution-",
        "NonCommercial for some of its non-Greek versions). Read a file's header before reusing it. The set as",
        "a whole is redistributed under the same terms it was received under, with attribution to the Perseus",
        "Digital Library, the Open Greek and Latin project, the Patristic Text Archive and the OGA deposit, and",
        "this note says what was changed. `.corpus-set.json` is the build report; `<corpus>/.snapshot` names",
        "each source directory.",
        "",
    ]
    with open(os.path.join(out, SET_README), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def place(src, dst, copy=False):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if copy:
        shutil.copy2(src, dst)
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def kit_entries(cts_text, urns):
    """The clone's `ti:translation` elements for the given URNs, in file order."""
    return [m.group(0) for m in TRANSLATION.finditer(cts_text) if m.group(2) in urns]


def merge_cts(snapshot_cts, entries):
    """`snapshot_cts` with `entries` inserted before the closing work element (whatever its prefix); the
    result must parse. An entry whose prefix differs from the target file's is re-prefixed."""
    if not entries:
        return snapshot_cts
    ends = list(WORK_END.finditer(snapshot_cts))
    if not ends:
        raise ValueError("no closing work element in __cts__.xml")
    end = ends[-1]; prefix = end.group(1) or ""
    fixed = []
    for e in entries:
        m = TRANSLATION.search(e)
        if not m:
            raise ValueError("an entry is not a kit translation element")
        own = m.group(1) or ""
        fixed.append(e if own == prefix else re.sub(r"(</?)" + re.escape(own) + r"(?=\w)", r"\1" + prefix, e))
    merged = snapshot_cts[:end.start()] + "\n" + "\n".join(fixed) + "\n" + snapshot_cts[end.start():]
    ET.fromstring(merged.encode("utf-8"))      # well-formedness only
    return merged


def build_corpus(name, snap_dir, clone_dir, out_dir):
    rep = {"snapshot": os.path.basename(snap_dir), "files": 0, "overlaid": 0, "skipped": 0, "works_merged": 0}
    snap_data, out_data = os.path.join(snap_dir, "data"), os.path.join(out_dir, "data")
    for dp, _, fns in os.walk(snap_data):
        rel = os.path.relpath(dp, snap_data)
        for f in fns:
            place(os.path.join(dp, f), os.path.join(out_data, rel, f), copy=(f == CTS))
            rep["files"] += 1
    with open(os.path.join(out_dir, ".snapshot"), "w") as fh:
        fh.write(rep["snapshot"] + "\n")
    rep["notices"] = copy_notices(snap_dir, out_dir)
    clone_data = os.path.join(clone_dir, "data") if clone_dir else None
    if not clone_data or not os.path.isdir(clone_data):
        return rep
    for dp, _, fns in os.walk(clone_data):
        kit = sorted(f for f in fns if KIT_FILE.search(f))
        if not kit:
            continue
        rel = os.path.relpath(dp, clone_data)
        out_cts = os.path.join(out_data, rel, CTS)
        if not os.path.isfile(out_cts):
            rep["skipped"] += len(kit)
            continue
        with open(os.path.join(dp, CTS), encoding="utf-8") as fh:
            clone_cts = fh.read()
        with open(out_cts, encoding="utf-8") as fh:
            snap_cts = fh.read()
        urns = set()
        for f in kit:
            urns.add(urn_of(clone_cts, f))
        entries = kit_entries(clone_cts, urns)
        if not entries:
            rep["skipped"] += len(kit)
            continue
        merged = merge_cts(snap_cts, entries)
        with open(out_cts, "w", encoding="utf-8") as fh:
            fh.write(merged)
        for f in kit:
            place(os.path.join(dp, f), os.path.join(out_data, rel, f), copy=True)     # a copy: the kit rewrites its exports in place, and a link would reach the source
            rep.setdefault("overlaid_files", []).append(os.path.join(os.path.basename(out_dir), "data", rel, f))
        rep["overlaid"] += len(kit)
        rep["works_merged"] += 1
    return rep


def urn_of(cts_text, filename):
    """The URN a kit translation file is registered under in its __cts__.xml: the file's stem
    (`tlg0060.tlg001.kit-eng1-high`) is the URN's last part."""
    stem = filename[:-len(".xml")]
    m = re.search(r"\burn=\"([^\"]*:" + re.escape(stem) + r")\"", cts_text)
    return m.group(1) if m else ""


def kit_files_not_overlaid(out):
    """Kit translation files under <out> that the last build did not overlay: the kit's own exports."""
    try:
        with open(os.path.join(out, MARKER)) as fh:
            overlaid = set(json.load(fh).get("overlaid_files", []))
    except (OSError, ValueError):
        overlaid = set()
    found = []
    for name in SNAPSHOT_CORPORA:
        for dp, _, fns in os.walk(os.path.join(out, name, "data")):
            for f in fns:
                rel = os.path.relpath(os.path.join(dp, f), out)
                if KIT_FILE.search(f) and rel not in overlaid:
                    found.append(rel)
    return found


def build(oga_root, clones, out, translations="none", replace=False):
    if os.path.lexists(out):
        if not os.path.isfile(os.path.join(out, MARKER)):
            sys.exit(f"refusing to replace {out}: it was not built by this script (no {MARKER})")
        if not replace:
            sys.exit(f"{out} exists; pass --replace to rebuild it")
        own = kit_files_not_overlaid(out)
        if own:
            sys.exit(f"refusing to replace {out}: it holds {len(own)} kit translation(s) exported into it "
                     f"(e.g. {own[0]}); they are the product, not an overlay")
        shutil.rmtree(out)
    os.makedirs(out)
    with open(os.path.join(out, MARKER), "w") as fh:
        json.dump({"set": "oga", "building": True}, fh)      # a build that fails half-way stays replaceable with --replace
    tr_root = None if translations == "none" else clones if translations == "clones" else translations
    report = {"set": "oga", "oga": os.path.abspath(oga_root), "clones": os.path.abspath(clones),
              "translations": translations if tr_root is None or translations == "clones" else os.path.abspath(tr_root), "corpora": {}}
    for name in SNAPSHOT_CORPORA:
        snap = find_snapshot(oga_root, name)
        if not snap:
            report["corpora"][name] = {"snapshot": None}
            continue
        report["corpora"][name] = build_corpus(name, os.path.join(oga_root, snap),
                                               os.path.join(tr_root, name) if tr_root else None, os.path.join(out, name))
    for name in PASSTHROUGH_CORPORA:
        link = passthrough_link(clones, out, name)
        if link:
            report["corpora"][name] = {"link": link}
    report["overlaid_files"] = [f for r in report["corpora"].values() for f in r.pop("overlaid_files", [])]
    write_set_readme(out, report)
    with open(os.path.join(out, MARKER), "w") as fh:
        json.dump(report, fh, indent=1)
    return report


def passthrough_link(clones, out, name):
    """Link <out>/<name> to the live clone <clones>/<name>, relative to <out> (`../canonical-latinLit` when the
    set sits beside the clones), so the set still points at its clones wherever the whole tree is put or cloned
    to; None when the clone is absent. An existing link is replaced."""
    src = os.path.join(clones, name)
    if not os.path.isdir(src):
        return None
    dst = os.path.join(out, name)
    link = os.path.relpath(os.path.abspath(src), os.path.abspath(out))
    if os.path.islink(dst):
        os.unlink(dst)
    os.symlink(link, dst)
    return link


def relink(clones, out, oga=None):
    """Repair an existing set for publication: point its pass-through links at <clones> again, relative (a set
    built when the links were absolute, or moved beside other clones), copy each corpus's notices from the
    snapshot (the report's `oga` directory, or <oga>) where the set lacks them, and write the set's README.
    The corpora's data/ is not touched. Returns {name: link}."""
    marker = os.path.join(out, MARKER)
    if not os.path.isfile(marker):
        raise SystemExit(f"{out} is not a corpus set built by this script ({MARKER} missing)")
    with open(marker) as fh:
        report = json.load(fh)
    oga_root = oga or report.get("oga")
    for name in SNAPSHOT_CORPORA:
        r = report.setdefault("corpora", {}).setdefault(name, {})
        snap = r.get("snapshot")
        if snap and oga_root and os.path.isdir(os.path.join(oga_root, snap)):
            r["notices"] = copy_notices(os.path.join(oga_root, snap), os.path.join(out, name))
    links = {}
    for name in PASSTHROUGH_CORPORA:
        dst = os.path.join(out, name)
        if os.path.lexists(dst) and not os.path.islink(dst):
            raise SystemExit(f"{dst} is a directory, not a link; nothing changed")
        link = passthrough_link(clones, out, name)
        if link:
            links[name] = link
            report.setdefault("corpora", {})[name] = {"link": link}
        elif os.path.islink(dst):
            os.unlink(dst)                                   # the clone is gone: no dangling link
            report.get("corpora", {}).pop(name, None)
    report["clones"] = os.path.abspath(clones)
    write_set_readme(out, report)
    with open(marker, "w") as fh:
        json.dump(report, fh, indent=1)
    return links


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--oga", default=None, help="directory holding canonical-greekLit-<id>/, First1KGreek-<id>/, pta_data-<id>/")
    ap.add_argument("--clones", required=True, help="the data-sources directory with the live clones")
    ap.add_argument("--out", required=True, help="the corpus set to write (replaced if built by this script before)")
    ap.add_argument("--translations", default="none", help="kit translations to overlay: none (default), clones, or a data-sources-shaped directory")
    ap.add_argument("--replace", action="store_true", help="rebuild an existing --out (refused when it holds the kit's own exports)")
    ap.add_argument("--relink", action="store_true", help="repair an existing --out for publication: point its pass-through links (Latin, reference works, kit-texts) at --clones again, relative, copy the corpora's licence and readme files from the snapshot (--oga, or the directory the set was built from) and write the set's README; the corpora's data/ is not touched")
    a = ap.parse_args()
    if a.relink:
        for name, link in relink(a.clones, a.out, a.oga).items():
            print(f"[oga-corpora] {name} -> {link}")
        print(f"[oga-corpora] notices and {SET_README} written in {a.out}")
        return
    if not a.oga:
        ap.error("--oga is required (the unpacked original_Greek_files directory)")
    if a.translations not in ("none", "clones") and not os.path.isdir(a.translations):
        sys.exit(f"--translations: {a.translations} is not a directory")
    rep = build(a.oga, a.clones, a.out, a.translations, a.replace)
    print(f"[oga-corpora] translations overlaid from: {rep['translations']}")
    for name, r in rep["corpora"].items():
        if "link" in r:
            print(f"[oga-corpora] {name}: live clone, linked")
        elif not r.get("snapshot"):
            print(f"[oga-corpora] {name}: NOT in the OGA snapshot, nothing served", file=sys.stderr)
        else:
            print(f"[oga-corpora] {name}: snapshot {r['snapshot']}, {r['files']} files; kit translations overlaid "
                  f"{r['overlaid']} in {r['works_merged']} works, skipped {r['skipped']} (work not in the snapshot)")


if __name__ == "__main__":
    main()
