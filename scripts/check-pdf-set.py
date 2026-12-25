#!/usr/bin/env python3
"""Check a hand-over PDF set (what `build_pdfs --out` collects, README "PDF export") is complete, current
and printable before it is handed on: every listed translation has a book, every book has a sound report
from one and the same build code, every file's measured margins keep the rule, every printable file has
its cover and every volume its parts, the index names every file and is whole, and nothing is listed as
failed. Findings are printed one per line; exit 0 when there are none, 1 otherwise.

    python3 scripts/check-pdf-set.py <folder> [--list <urns file> [--label <label>]] [--builder <fingerprint>] [--min-margin 0.5]

`--list` is the queue's exported_urns.txt (translation URNs; a work's book is `<work>.<edition>+<label>.pdf`);
with `--label`, only the listed translations of that version label are expected in this set (a queue's list
names every level's editions, and each label has a set of its own).
`--builder` is the fingerprint every report must carry (document.TEMPLATE_VERSION in the container:
`docker exec scaife-viewer python manage.py shell -c "from sv_pdl.localpdf import document; print(document.TEMPLATE_VERSION)"`;
a bare `python -c` fails, the module needs Django's settings);
without it the set must still be of one builder. The margin rule is the viewer's (printrules.MARGIN_MIN_IN)."""
import argparse
import csv
import glob
import json
import os
import re
import sys

SIDES = ("inside", "outside", "top", "bottom")
TOLERANCE = 0.01


def kind(name):
    if name.endswith(".cover.pdf"):
        return "cover"
    if re.search(r"\.vol\d+\.pdf$", name):
        return "volume"
    if name.endswith(".json"):
        return "report"
    return "book" if name.endswith(".pdf") else "other"


def margin_findings(what, m, gutter, least):
    if m is None:
        return [f"{what}: margins not measured"]
    out = []
    for side in SIDES:
        need = max(least, gutter or 0) if side == "inside" else least
        v = m.get(side)
        if v is None:
            out.append(f"{what}: {side} margin not measured")
        elif v < need - TOLERANCE:
            out.append(f"{what}: {side} margin {v} in under {need:g} in")
    return out


# report fields that list the passages a pairing rule acted on; the summary names every one of them, so
# a rule's reach across the set is read before the set is handed on, not after (the notes-as-text rule
# was found firing on an edition's tables only in the rendered books, three runs late)
RULES = ("notes_as_text", "missing_right", "unowed_right", "folded_up_left", "folded_up_right", "divisions_left_only",
         "divisions_right_only", "back_matter_left", "uncited_left", "uncited_right", "undeclared_left", "undeclared_right")


def rule_lines(rules, most=40):
    """One line per rule that fired: its passage count, book count and, up to `most` passages, each book's refs."""
    lines = []
    for key, books in rules.items():
        n = sum(len(v) for v in books.values())
        line = f"rule {key}: {n} passage(s) in {len(books)} book(s)"
        if n <= most:
            line += "; " + "; ".join(f"{b}: {', '.join(v)}" for b, v in books.items())
        lines.append(line)
    return lines


def check(folder, urns=None, builder=None, least=0.5, label=None):
    """The findings for `folder` (strings), and a summary dict."""
    findings = []
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(folder, "*")))
    books = [n for n in names if kind(n) == "book"]
    builders = {}
    rules = {}
    volume_files = 0
    for b in books:
        base = b[:-len(".pdf")]
        rp = os.path.join(folder, base + ".json")
        if not os.path.isfile(rp):
            findings.append(f"{b}: no report"); continue
        try:
            r = json.load(open(rp, encoding="utf-8"))
        except Exception as e:
            findings.append(f"{b}: report unreadable ({e})"); continue
        if r.get("error") or not r.get("pages"):
            findings.append(f"{b}: report is a failed build's ({(r.get('error') or 'no page count')[:80]})"); continue
        builders[r.get("builder")] = builders.get(r.get("builder"), 0) + 1
        for key in RULES:
            if r.get(key):
                rules.setdefault(key, {})[b[:-len(".pdf")]] = [str(x) for x in r[key]]
        if builder and r.get("builder") != builder:
            findings.append(f"{b}: built by {r.get('builder')}, not {builder}")
        pr = r.get("print") or {}
        status = pr.get("status", "")
        vols = r.get("volumes") or []
        if "not printable" in status:
            findings.append(f"{b}: {status}")
        elif not status.startswith(("printable", "over ")):
            findings.append(f"{b}: print status missing ({status!r})")
        findings += margin_findings(b, pr.get("margins_in"), pr.get("gutter_in"), least)
        if status.startswith("printable") and not os.path.isfile(os.path.join(folder, base + ".cover.pdf")):
            findings.append(f"{b}: printable but no cover")
        for v in vols:
            n = v.get("n")
            vb, vc = f"{base}.vol{n}.pdf", f"{base}.vol{n}.cover.pdf"
            if not os.path.isfile(os.path.join(folder, vb)):
                findings.append(f"{b}: volume {n} of {len(vols)} missing ({vb})")
            else:
                volume_files += 1
            if "not printable" in (v.get("status") or ""):
                findings.append(f"{vb}: {v.get('status')}")
            elif not os.path.isfile(os.path.join(folder, vc)):
                findings.append(f"{vb}: no cover")
            findings += margin_findings(vb, v.get("margins_in"), v.get("gutter_in"), least)
    if len(builders) > 1:
        findings.append("more than one build code in the set: " + ", ".join(f"{k} ({v})" for k, v in sorted(builders.items(), key=lambda kv: -kv[1])))
    # the index: whole, one row per book and volume, every row a file that exists
    ip = os.path.join(folder, "INDEX.csv")
    rows = []
    try:
        with open(ip, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        listed = {r.get("file") for r in rows}
        for r in rows:
            if not os.path.isfile(os.path.join(folder, r.get("file") or "")):
                findings.append(f"INDEX.csv names a file that is not there: {r.get('file')}")
        for b in books:
            if b not in listed:
                findings.append(f"{b}: not in INDEX.csv")
        expected = len(books) + volume_files
        if len(rows) != expected:
            findings.append(f"INDEX.csv has {len(rows)} rows for {len(books)} books and {volume_files} volume files")
    except FileNotFoundError:
        findings.append("INDEX.csv missing")
    except (UnicodeDecodeError, csv.Error) as e:
        findings.append(f"INDEX.csv unreadable: {e}")
    fp = os.path.join(folder, "FAILED.txt")
    if os.path.isfile(fp):
        failed = [l for l in open(fp, encoding="utf-8", errors="replace").read().splitlines() if l.strip()]
        for l in failed:
            findings.append(f"FAILED.txt: {l[:160]}")
    else:
        findings.append("FAILED.txt missing")
    if not os.path.isfile(os.path.join(folder, "README.md")):
        findings.append("README.md missing")
    # the list: every translation has a book
    missing = []
    if urns is not None:
        for u in urns:
            m = re.match(r"urn:cts:[^:]+:([^.]+\.[^.]+)\.(\S+)$", u.strip())
            if not m:
                findings.append(f"list: not a version URN: {u}"); continue
            work, lab = m.group(1), m.group(2)
            if label and lab != label:
                continue
            if not any(b.startswith(work + ".") and b.endswith("+" + lab + ".pdf") for b in books):
                missing.append(u.strip())
        for u in missing:
            findings.append(f"list: no book for {u}")
    return findings, {"books": len(books), "volume_files": volume_files, "covers": sum(1 for n in names if kind(n) == "cover"),
                      "index_rows": len(rows), "builders": builders, "listed": len(urns) if urns is not None else None, "listed_without_book": len(missing), "rules": rules}  # listed: the whole list, label or not


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--list", help="the queue's exported_urns.txt: every translation URN in it must have a book")
    ap.add_argument("--label", help="with --list: only the listed translations of this version label belong to this set")
    ap.add_argument("--builder", help="the build code fingerprint every report must carry")
    ap.add_argument("--min-margin", type=float, default=0.5, help="inches, every side of every page (default 0.5)")
    a = ap.parse_args(argv)
    urns = [l for l in open(a.list, encoding="utf-8").read().splitlines() if l.strip()] if a.list else None
    findings, summary = check(a.folder, urns, a.builder, a.min_margin, a.label)
    print(f"{summary['books']} books, {summary['volume_files']} volume files, {summary['covers']} covers, {summary['index_rows']} index rows, "
          f"builders {summary['builders']}" + (f", {summary['listed']} listed translations, {summary['listed_without_book']} without a book" if urns is not None else ""))
    for line in rule_lines(summary["rules"]):
        print(line)
    for f in findings:
        print(f)
    print("OK: nothing is wrong with the set" if not findings else f"{len(findings)} finding(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
