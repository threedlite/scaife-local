"""One build: data, template, Typst, the files into the cache, the report beside them.
Small pairs (the two files together under PDF_SYNC_BYTES) build inside the request; larger
ones in a daemon thread, the request answering with the waiting page meanwhile.

The book is typeset for print on demand (printrules.py, KDP's figures): the inside margin
follows the page count, so the book is set with the margin its estimated length needs, the
pages are counted, and it is set again when the count asks for a wider margin (`typeset`;
a wider margin adds pages, so the loop runs until the margin matches the count, at most
four times); a short book ends with pages up to the printer's minimum, each saying it is
left blank (so none is a blank page); a book over the printer's maximum is also built as volumes cut before
division starts (`printrules.plan_volumes`), each typeset the same way; and every printable
file gets a cover (typst/cover.typ) sized to its page count. The whole book is always built
(`<key>.pdf`, what the viewer serves); the volumes and covers are the hand-over set's print
files (collect.py). Every finished file is measured (`ink_margins_in`, poppler's pdftotext: the
least distance from any ink to the trim on each side over all its pages) against the printer's
margins (printrules.margin_faults: half an inch on every side, the gutter inside), and a breach
makes the file not printable. The report says what print made of it (`print`, `volumes`)."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

from django.conf import settings

from pypdf import PdfReader

from . import cache, document, printrules, render


def pair_bytes(left, right=None):
    return os.stat(left.metadata.path).st_size + (os.stat(right.metadata.path).st_size if right is not None else 0)


def synchronous(left, right=None):
    return pair_bytes(left, right) <= settings.PDF_SYNC_BYTES


def count_pages(path):
    return len(PdfReader(path).pages)


def typeset(tmp, data, compile=render.compile, pages_of=count_pages, estimate=None):
    """Typeset `data` in `tmp` with the gutter its page count requires: start from the estimate
    (words, or `estimate` pages), count, and set again while the count asks for another gutter.
    Returns (pages, gutter_in, typst seconds); out.pdf is the result."""
    words = sum(len(u["src"]) + len(u["tgt"]) for u in data["units"])
    guess = estimate or printrules.estimate_pages(words)
    secs, pages = 0.0, None
    for _ in range(4):
        data["meta"]["gutter_mm"] = printrules.gutter_mm(guess)
        data["meta"]["margins"] = printrules.margins_mm(guess)      # what the template sets (edition.typ), all four sides
        document.write(tmp, data)
        secs += compile(tmp)
        pages = pages_of(os.path.join(tmp, "out.pdf"))
        if printrules.gutter_mm(pages) == data["meta"]["gutter_mm"]:
            break
        guess = pages
    return pages, printrules.gutter_in(guess), secs


def ink_margins_in(path, pdftotext=None):
    """The least distance in inches from any ink to the trim on each side of the pages of `path`, over all
    its pages: {"inside", "outside", "top", "bottom"} (odd pages are rectos, whose outer edge is the right;
    even pages versos). Measured with pdftotext's word boxes (the ink is type; the only rule drawn is inside
    the text block). None when the tool is not there or fails, so a book is never failed for want of the
    measurer: the report then carries no margins."""
    try:
        r = subprocess.run([pdftotext or settings.PDF_PDFTOTEXT_BIN, "-bbox", path, "-"], capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    least = {"inside": None, "outside": None, "top": None, "bottom": None}
    def low(side, v):
        if least[side] is None or v < least[side]: least[side] = v
    for n, page in enumerate(re.split(r"<page ", r.stdout)[1:], start=1):
        size = re.match(r'width="([\d.]+)" height="([\d.]+)"', page)
        words = re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"', page)
        if not size or not words:
            continue
        w, h = float(size.group(1)), float(size.group(2))
        x0 = min(float(b[0]) for b in words); y0 = min(float(b[1]) for b in words)
        x1 = max(float(b[2]) for b in words); y1 = max(float(b[3]) for b in words)
        left, right = x0 / 72, (w - x1) / 72
        low("outside", right if n % 2 else left); low("inside", left if n % 2 else right)
        low("top", y0 / 72); low("bottom", (h - y1) / 72)
    if least["top"] is None:
        return None
    return {k: round(v, 3) for k, v in least.items()}


def pad(tmp, data, pages, compile=render.compile):
    """Blank pages at the end for a short book (printrules.pad_pages); returns (pages, padded)."""
    n = printrules.pad_pages(pages)
    if n:
        data["meta"]["pad_pages"] = n
        data["meta"]["pad_text"] = printrules.PAD_TEXT
        document.write(tmp, data)
        compile(tmp)
    return pages + n, n


def cover_data(meta, pages, volume=None):
    page = meta["page"]
    w, h = printrules.TRIM_IN[page]
    back = [p for p in (meta.get("quality", ""), meta.get("project", "")) if p]
    back.append(f"{meta['src_lang_name']} text: {meta['src_urn']}." + (f" {meta['src_source']}." if meta.get("src_source") else ""))
    if meta.get("bilingual"):
        back.append(f"{meta['tgt_lang_name']} translation: {meta['tgt_urn']}.")
    subtitle = f"{meta['src_lang_name']} text" + (f" with {meta['tgt_lang_name']} translation" if meta.get("bilingual") else "")
    spine_text = f"{meta['author']} · {meta['title']}" + (f" · {volume['n']}" if volume else "") if pages >= printrules.SPINE_TEXT_MIN_PAGES else ""
    return {"author": meta["author"], "title": meta["title"], "subtitle": subtitle,
            "volume": volume["label"] if volume else "",                       # the cover tells the volumes of a set apart by their range
            "translator": meta.get("translator", ""), "back": back, "spine_text": spine_text,
            "trim_w": w, "trim_h": h, "bleed": printrules.BLEED_IN, "safe": printrules.SAFE_IN,
            "spine": printrules.spine_in(pages), "spine_clear": printrules.SPINE_TEXT_CLEAR_IN,
            "barcode_w": printrules.BARCODE_IN[0], "barcode_h": printrules.BARCODE_IN[1], "pages": pages}


def make_cover(tmp, meta, pages, dest, volume=None, compile=render.compile):
    document.write_cover(tmp, cover_data(meta, pages, volume))
    compile(tmp, main="cover.typ", out="cover.pdf")
    shutil.move(os.path.join(tmp, "cover.pdf"), dest)


def build(left, right=None, page=None, compile=render.compile, pages_of=count_pages, measure=None):
    """Build unless another build holds the marker. Returns the report, or None when skipped.
    A finished build (book and sound report in the cache) is read back; one left with a failed
    build's report, or without a report, is cleared and set again."""
    k = cache.key(left, right, page)
    p = cache.paths(k)
    if finished(p):
        return read_report(p)
    if not cache.claim(p):
        return None
    if os.path.exists(p["pdf"]):             # a book whose report is a failed build's or missing: not a finished build, set again
        cache.clear(k)
    tmp = tempfile.mkdtemp(prefix="pdf-", dir=settings.PDF_CACHE_DIR)
    t0 = time.time()
    try:
        data, report = document.build_data(left, right, page)
        meta = data["meta"]
        pages, gutter, secs = typeset(tmp, data, compile, pages_of)
        pages, padded = pad(tmp, data, pages, compile)
        out = os.path.join(tmp, "out.pdf")
        measure = measure or ink_margins_in
        margins = measure(out)
        faults = printrules.margin_faults(margins, gutter)
        books = len(meta["labels"]) > 1
        plan = printrules.plan_volumes(data["units"], pages, books=books)
        volumes = []
        if len(plan) > 1:
            for n, (a, b) in enumerate(plan, start=1):
                vol = {"n": n, "of": len(plan), "label": printrules.volume_label(data["units"][a:b], meta["labels"], books)}
                vdata = {"meta": {**meta, "volume": vol, "pad_pages": 0}, "units": data["units"][a:b]}
                vtmp = os.path.join(tmp, f"vol{n}")
                os.makedirs(vtmp)
                vpages, vgutter, vsecs = typeset(vtmp, vdata, compile, pages_of, estimate=max(1, int(pages * (b - a) / len(data["units"]))))
                vpages, vpadded = pad(vtmp, vdata, vpages, compile)
                secs += vsecs
                vmargins = measure(os.path.join(vtmp, "out.pdf"))
                vfaults = printrules.margin_faults(vmargins, vgutter)
                vp = cache.paths(k, volume=n)
                make_cover(vtmp, meta, vpages, vp["cover"], vol, compile)
                shutil.move(os.path.join(vtmp, "out.pdf"), vp["pdf"])
                volumes.append({"n": n, "of": len(plan), "label": vol["label"], "pages": vpages, "gutter_in": vgutter, "padded": vpadded,
                                "margins_in": vmargins, "units": b - a, "status": printrules.status(vpages, vpadded, faults=vfaults)})
        elif printrules.status(pages, padded, faults=faults).startswith("printable"):
            make_cover(tmp, meta, pages, p["cover"], None, compile)
        report.update({"pages": pages, "typst_seconds": round(secs, 2), "seconds": round(time.time() - t0, 2),
                       "covers": printrules.volume_label(data["units"], meta["labels"], books) if data["units"] else "",   # the range the book holds ("Books 1–5")
                       "bytes": os.path.getsize(out), "left": str(left.urn), "right": str(right.urn) if right is not None else "",
                       "built": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "print": {"page": meta["page"], "trim_in": list(printrules.TRIM_IN[meta["page"]]), "gutter_in": gutter, "padded": padded,
                                 "margin_min_in": printrules.MARGIN_MIN_IN, "margins_in": margins,     # the rule, and the least distance measured from ink to trim per side (None: not measured)
                                 "status": printrules.status(pages, padded, len(volumes), faults), "cover": os.path.exists(p["cover"])},
                       "volumes": volumes})
        with open(p["report"], "w") as f:
            json.dump(report, f, indent=1)
        shutil.move(out, p["pdf"])
    except Exception as e:
        with open(p["report"], "w") as f:
            json.dump({"error": str(e)[-2000:], "left": str(left.urn), "right": str(right.urn) if right is not None else "",
                       "built": time.strftime("%Y-%m-%dT%H:%M:%S")}, f, indent=1)
        raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        cache.release(p)
    try:                                      # housekeeping after the book is complete: its trouble is never the book's failure
        cache.evict()
    except OSError:
        pass
    return report


def finished(p):
    """A cache entry is a finished build when its book and a report with its page count are both there;
    a book beside a failed build's report (an error after the book was in place) or without one is not."""
    return os.path.exists(p["pdf"]) and bool(read_report(p).get("pages"))


def start_background(left, right=None, page=None):
    def run():
        try:
            build(left, right, page)
        except Exception:
            pass    # the report carries the error; the waiting page shows it
    t = threading.Thread(target=run, name="localpdf-build", daemon=True)
    t.start()
    return t


def read_report(p):
    try:
        with open(p["report"]) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
