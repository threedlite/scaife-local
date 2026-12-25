"""A set of built PDFs for handing over (`build_pdfs --out DIR`): every pair's PDF copied out of the
hash-named cache under a readable name (document.file_name: `<work>.<edition>+<translation>.pdf`),
its build report beside it as JSON, its print cover (`.cover.pdf`) and, for a book over the
printer's maximum, its volumes (`.vol<n>.pdf`, each with a cover), `INDEX.csv` with one row per
book file (the work's names, URNs, pages, units, seconds, the translation's quality record from its
TEI header verbatim: figures and a relative score, never a verdict; what print makes of the file, its
volume and its cover), `FAILED.txt` with one line per pair that did not build, and a `README.md`
saying what the set is and how it was made. The cache evicts least-served files above
PDF_CACHE_MAX_MB, so each PDF is copied out as soon as it is built; a run over a whole corpus set
(the OGA set's low pass: GREEK_PLAN 4.10 of the translate_kit) then survives the cache.

With `update=True` (`build_pdfs --update`) a PDF already in `out` that is newer than both texts'
files and whose report names the current build code (document.build_version) is kept, and only the
rest is built: the translate_kit's queue runs this after every export, so the set grows as
translations land and a re-exported edition gets a fresh book and a change to the build code replaces
every PDF on the next run. The index is written from the files in `out` (each PDF's report and its
translation's header), never from an earlier index, so two runs over the same directory (the queue's
refresh and a backlog build beside it) agree on it. A stale PDF (its text or the code changed since)
is removed before its rebuild, so the set never holds one silently; a pair that fails is listed in
FAILED.txt and tried again on the next run (a cache entry carrying a failed build's report is set again,
not read back), so is a pair another build held that still had no book when the run ended (with
several builders on one set, the last to finish never hides an earlier one's failure), and so is a
pair whose build found no words on the source side against a translation with words (its edition rendered in a shape the word rules do not read: a
book with every left-hand page blank is a failure, not a deliverable); and `out` becomes exactly the
set of the pairs given: a PDF there of a pair not given (a translation that no longer belongs to the
set) is removed with its report and row, unless the run is given `known`, the pairs the library holds
beyond those given (`build_pdfs --urns`): then only a PDF of a pair the library no longer holds is removed,
and a PDF of a pair another build made from a newer list stays (a queue's refresh exported and built a
work in the minute a backlog build from an earlier copy of the queue's list started: the backlog removed
the new book as not in its list, 2026-12-20). With a `budget` (seconds, `--budget`) the run starts no new
build once the budget is spent: pairs without a PDF come first, stale ones after, and what is left
over is deferred to the next run (its old file stays, counted in the result as `deferred`), so a
refresh inside a translation queue never holds the queue for long and a code change's rebuild of the
whole set is spread over the runs, or done by a build beside the queue. Builds beside each other agree
on the index: a book another builder finished during the run (held when this run reached it) gets its
row from its files before the index is written, and the three folder files are written whole or not at
all (`write_whole`: the content goes to a part file that replaces the file in one step), so a reader,
or another build ending in the same folder at the same moment, never sees a torn file (2026-12-22:
four builds ended within seconds of one another and INDEX.csv ended in the tail of a longer one)."""
import csv
import glob
import json
import os
import shutil
import time

from . import build, cache, document, header

COLUMNS = ["file", "author", "work", "edition", "translation", "pages", "units", "seconds", "bytes",
           "quality", "translator", "date", "source", "print", "volume", "cover", "covers"]


def editions_for(hdr, editions):
    """The editions a translation is paired with, one book each: every edition of the work its header
    names as a digital source (`source_urns`, in the header's order), so a work whose source text the
    repository keeps in several edition files, one per range of books, gets a book per file, each
    covering the books that file holds; a header naming none gets the work's first edition."""
    named = [e for u in hdr.get("source_urns") or [hdr.get("source_urn", "")] for e in editions if str(e.urn) == u]
    return named or editions[:1]


def label_matches(label, version_label, exact=False):
    """`--label`: a prefix of the translation's version label, or the whole label with `--exact`
    (`kit-eng1` then leaves `kit-eng1-high` out)."""
    return version_label == label if exact else version_label.startswith(label)


def size_of(path):
    """The file's size, or "" when it is not there (or another builder took it between two looks)."""
    try:
        return os.path.getsize(path)
    except OSError:
        return ""


def read_report(out, fname):
    try:
        with open(os.path.join(out, fname[:-len(".pdf")] + ".json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def up_to_date(out, fname, left, right):
    """The PDF `fname` in `out` exists, its report beside it names the current build code, and it
    is newer than both texts' files."""
    pdf = os.path.join(out, fname)
    if not os.path.isfile(pdf):
        return False
    if read_report(out, fname).get("builder") != document.TEMPLATE_VERSION:
        return False
    newest = max(os.path.getmtime(t.metadata.path) for t in (left, right) if t is not None)
    try:
        return os.path.getmtime(pdf) >= newest
    except FileNotFoundError:          # another builder on the set removed the stale book between the two looks
        return False


def pair_files(left, right):
    """Every file name of a pair in a hand-over set: book, cover, volumes and their covers, reports."""
    base = document.file_name(left, right, "pages")[:-len(".pdf")]
    return base, [base + ".pdf", base + ".json", base + ".cover.pdf"]


def remove_files(paths):
    """Remove `paths`; one already gone is what was wanted (several builders on one set reach the same
    stale pair in the same moment, and the second must not die on the first's removal)."""
    for f in paths:
        try:
            os.remove(f)
        except FileNotFoundError:
            pass


def remove_pair(out, left, right):
    base, _ = pair_files(left, right)
    remove_files(glob.glob(os.path.join(out, glob.escape(base) + ".*")))


def rows_for(out, left, right, report, read_header):
    """The index rows of a pair from its report: the book, then each volume."""
    author, work = document.names(right if right is not None else left)
    hdr = read_header(right.metadata.path) if right is not None else {}
    common = {"author": author, "work": work, "edition": str(left.urn), "translation": str(right.urn) if right is not None else "",
              "units": report.get("units", ""), "seconds": report.get("seconds", ""),
              "quality": hdr.get("quality", ""), "translator": hdr.get("translator", ""), "date": hdr.get("date", ""), "source": hdr.get("source", ""),
              "covers": report.get("covers", "")}
    pr = report.get("print", {})
    cover = document.file_name(left, right, "cover")
    rows = [{**common, "file": document.file_name(left, right, "pages"), "pages": report.get("pages", ""), "bytes": report.get("bytes", ""),
             "print": pr.get("status", ""), "volume": "", "cover": cover if os.path.isfile(os.path.join(out, cover)) else ""}]
    for v in report.get("volumes", []):
        fname = document.file_name(left, right, "pages", volume=v["n"])
        rows.append({**common, "file": fname, "pages": v.get("pages", ""), "bytes": size_of(os.path.join(out, fname)),
                     "print": v.get("status", ""), "volume": f"{v['n']} of {v['of']}: {v['label']}", "cover": document.file_name(left, right, "cover", volume=v["n"])})
    return rows


def copy_out(out, left, right, report):
    """The built files from the cache into `out`: the book, its cover, the volumes and theirs."""
    k = cache.key(left, right)
    p = cache.paths(k)
    shutil.copyfile(p["pdf"], os.path.join(out, document.file_name(left, right, "pages")))   # its time is the copy's, so it is newer than the texts it was made from
    if os.path.isfile(p["cover"]):
        shutil.copyfile(p["cover"], os.path.join(out, document.file_name(left, right, "cover")))
    for v in report.get("volumes", []):
        vp = cache.paths(k, volume=v["n"])
        shutil.copyfile(vp["pdf"], os.path.join(out, document.file_name(left, right, "pages", volume=v["n"])))
        if os.path.isfile(vp["cover"]):
            shutil.copyfile(vp["cover"], os.path.join(out, document.file_name(left, right, "cover", volume=v["n"])))
    with open(os.path.join(out, document.file_name(left, right, "pages")[:-len(".pdf")] + ".json"), "w") as f:
        json.dump(report, f, indent=1)


def collect(pairs, out, builder=build.build, read_header=header.read, log=print, err=print, label="", update=False, budget=None, known=None):
    """Build (or take from the cache) every (left, right) pair and copy it into `out`. Returns
    {"built", "failed", "skipped", "kept", "removed", "deferred"} counts; the files named above are
    written into `out`. `update`: keep the PDFs already in `out` that are newer than their texts,
    and remove those of pairs not given; with `known` (the pairs the library holds that this run was
    not given, a partial run from a list) a PDF of a known pair stays and only one of a pair the
    library no longer holds is removed. `budget`: seconds after which no new build starts.
    A pair another build held (skipped) that still has no book in `out` when this run ends is listed
    in FAILED.txt with that note, so that with several builders on one set the last to finish never
    hides a failure an earlier one met."""
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    rows, failed, skipped, kept, removed, deferred, built, held = [], [], 0, 0, 0, 0, 0, []
    bases = {pair_files(left, right)[0] for left, right in pairs}
    keep = bases | {pair_files(left, right)[0] for left, right in known} if known is not None else bases
    for pdf in sorted(glob.glob(os.path.join(out, "*.pdf"))):          # no longer in the set (nor, from a list, in the library)
        base = os.path.basename(pdf)[:-len(".pdf")]
        base = base.split(".vol")[0] if ".vol" in base else base[:-len(".cover")] if base.endswith(".cover") else base
        if base not in keep:
            remove_files(glob.glob(os.path.join(out, glob.escape(base) + ".*")))
            removed += 1
    fresh = lambda left, right: update and up_to_date(out, document.file_name(left, right, "pages"), left, right)
    absent = lambda left, right: not os.path.isfile(os.path.join(out, document.file_name(left, right, "pages")))
    order = sorted(pairs, key=lambda pr: (0 if absent(*pr) else 1))    # a translation without a book first, a stale book after
    for left, right in order:
        name = f"{left.urn} + {right.urn if right is not None else '-'}"
        if fresh(left, right):
            kept += 1
            rows += rows_for(out, left, right, read_report(out, document.file_name(left, right, "pages")), read_header)
            continue
        if budget is not None and time.time() - t0 > budget:
            deferred += 1
            if not absent(left, right):                                 # the old book stays until its turn comes
                rows += rows_for(out, left, right, read_report(out, document.file_name(left, right, "pages")), read_header)
            continue
        remove_pair(out, left, right)                                   # a PDF older than its text never stays
        try:
            report = builder(left, right)
        except Exception as e:                       # one pair's failure never ends the run: it is listed
            failed.append((name, str(e)[-500:].replace("\n", " ")))
            err(f"{name}: failed: {e}")
            continue
        if report is None:
            skipped += 1
            held.append((left, right, name))
            log(f"{name}: another build holds it; not collected")
            continue
        if report.get("error"):                      # a cache entry whose report is a failed build's (two builders on one volume collided): not a book
            failed.append((name, report["error"][-500:].replace("\n", " ")))
            err(f"{name}: failed: {report['error']}")
            continue
        if empty_side(report):
            failed.append((name, empty_side(report)))
            err(f"{name}: failed: {empty_side(report)}")
            continue
        copy_out(out, left, right, report)
        built += 1
        rows += rows_for(out, left, right, report, read_header)
        log(f"{name}: {report.get('pages')} pages, {report.get('units')} units, {report.get('seconds')} s -> {document.file_name(left, right, 'pages')}"
            + (f" ({len(report['volumes'])} volumes)" if report.get("volumes") else ""))
    listed = {r["file"] for r in rows}
    for left, right in list(pairs) + list(known or []):                 # a book another builder finished meanwhile (a backlog built beside the queue), or of a known pair this run was not given: its row from its files
        fname = document.file_name(left, right, "pages")
        if fname not in listed and os.path.isfile(os.path.join(out, fname)) and os.path.isfile(os.path.join(out, fname[:-len(".pdf")] + ".json")):
            rows += rows_for(out, left, right, read_report(out, fname), read_header)
    listed = {r["file"] for r in rows}
    for left, right, name in held:                                      # held by another build and still no book: said so, never silently absent
        if document.file_name(left, right, "pages") not in listed:
            failed.append((name, "another build held it and had left no book when this run ended; the next run builds it"))
    rows.sort(key=lambda r: r["file"])
    def index(f):
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    write_whole(os.path.join(out, "INDEX.csv"), index)
    write_whole(os.path.join(out, "FAILED.txt"), lambda f: f.write("".join(f"{n}\t{e}\n" for n, e in failed)))
    write_whole(os.path.join(out, "README.md"), lambda f: f.write(readme(len(rows), len(failed), skipped, label, time.time() - t0, built, deferred)))
    return {"built": built, "failed": len(failed), "skipped": skipped, "kept": kept, "removed": removed, "deferred": deferred}


def write_whole(path, write):
    """Writes a folder file (INDEX.csv, FAILED.txt, README.md) whole or not at all: `write` fills a part
    file beside it, which then replaces the file in one step, so a reader, or another build ending in
    the same folder at the same moment, never sees a torn or half-written file; a writer that dies
    leaves the old file as it was and no part file behind."""
    part = f"{path}.part-{os.getpid()}"
    try:
        with open(part, "w", newline="", encoding="utf-8") as f:
            write(f)
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)


def empty_side(report):
    """Why a built pair is still a failure: one side has words and the other none, so the words
    of an edition were not found (the stylesheet rendered it in a shape markup.leaves does not
    read); or units but no words on either side (eight blank books were served so, 2026-12-21:
    schemes citing below a numbered division they do not declare, or `seg` leaves the reader does
    not render as passages); empty when both sides have words, or the report has no units."""
    s, t = report.get("source_words"), report.get("translation_words")
    if s == 0 and t == 0 and report.get("units"):
        return f"no words on either side in {report['units']} units: neither edition's words were found by the pairing"
    if s == 0 and t:
        return f"no source words against {t} translation words: the edition's words were not found"
    if t == 0 and s and report.get("right"):
        return f"no translation words against {s} source words: the translation's words were not found"
    return ""


def readme(total, failed, skipped, label, seconds, built=None, deferred=0):
    lab = f" labelled `{label}`" if label else ""
    made = f"{total} book file(s)" + (f" ({built} built on the last run, the rest kept from earlier runs)" if built is not None and built != total else " built")
    left = f" {deferred} pair(s) were deferred to the next run (the run's time budget was spent; their earlier files stay meanwhile)." if deferred else ""
    return f"""# Facing-page PDFs of the kit's translations{lab}

Made {time.strftime('%Y-%m-%d %H:%M')} by the local Scaife viewer's PDF export (`manage.py build_pdfs --out`):
{made}, {failed} pair(s) listed in `FAILED.txt` (failed on the last run, with the error, or held by another
build and still without a book when the run ended), {skipped} skipped because another build held them; the
last run took {seconds / 60:.0f} minutes.{left}

Each PDF is one work as a book: the source text on every left-hand page and the translation facing it,
the same passages on both pages of each spread (5.5 × 8.5 in pages in order; a passage missing on one side leaves a
dash; text in braces is text the edition's editor struck out, and a passage struck out whole, one without
words, or one whose words are all the editor's in another script, such as a Latin source reference or lacuna
note in a Greek edition, faces a blank, since no translation is owed for it). Its title page names author, work, the print edition behind the digital source and the translator;
the "About this translation" page carries the translation's quality record from its TEI header verbatim,
figures and a relative score, never a verdict. The build report beside each PDF (`.json`) holds its counts.

The files are made to Amazon KDP's paperback rules (black ink, white paper, 5.5 × 8.5 in trim, no bleed):
the inside margin follows the page count and every margin keeps at least half an inch, ink to trim, which the build
measures on every finished file (a breach makes it not printable, `print` column), fonts are embedded,
a book short of 24 pages ends with pages saying "This page intentionally left blank.", as many as bring it to 24,
and a book over 828 pages is also delivered as volumes cut before its divisions (`.vol1.pdf`, `.vol2.pdf`, …),
each a book of its own. Every printable file has a plain cover beside it (`.cover.pdf`: back, spine and front
with bleed, the barcode corner left white, spine text only where the printer allows it). The `print` column
says what the printer makes of each file.

`INDEX.csv` has one row per book file: {', '.join(COLUMNS)}. File names are `<work>.<edition>+<translation>.pdf`
with the CTS identifiers of the two texts, `.vol<n>` before the extension for a volume, `.cover.pdf` for a cover.
`covers` is the range of top divisions the file holds ("Books 1–5"); a work whose source text comes in several
edition files has one book per file, told apart by that range.
"""
