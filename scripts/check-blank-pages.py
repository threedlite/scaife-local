#!/usr/bin/env python3
"""Blank facing pages in a set of books, before the set is handed on:

    python3 scripts/check-blank-pages.py <folder or zip of the set> [--jobs 8] [--front 5]

Every book PDF of the set (not the covers, not the volume parts: `<key>.pdf`) is read page by page
(poppler's pdftotext). A text page whose body is empty while the page facing it holds text is a
blank facing page: the source side ran out pages before its translation did (or the other way round),
or one side of the pair rendered nothing. The front matter's own blank (the page before the text, which
begins on a verso; `--front`, printrules.FRONT_PAGES) and the padding pages at the end are not counted.
Prints one line per book with such pages (count and the first page numbers) and the totals; exit 1
when any book has one. Pure function `blank_facing` for the tests."""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import zipfile

HEAD_LINES = 1          # the running head: the first non-empty line of a page
PAD_WORDS = 6           # a page with this many words or fewer at the end of the book is padding or blank
TEXT_WORDS = 60         # a facing page with this many words holds text


def page_words(text):
    """Words on a page below its running head."""
    lines = [l for l in text.splitlines() if l.strip()]
    return sum(len(l.split()) for l in lines[HEAD_LINES:]) if lines else 0


def blank_facing(counts, front=5, least=TEXT_WORDS):
    """Page numbers (1-based) of the blank pages that face a page of text, from per-page body word counts
    in page order. A verso is an even page, its recto the next. The front matter's own blank is skipped:
    the first blank page of the book when every page before it holds words (the recto before the text,
    which begins on a verso; a long contents list pushes it past page `front`, so `front` is only the
    earliest it can be). The padding pages at the end are not counted either."""
    body = list(counts)
    while body and body[-1] <= PAD_WORDS:
        body.pop()
    first_blank = next((i + 1 for i, c in enumerate(body) if c == 0), None)   # the front matter's blank: the first blank page, every page before it with words
    out = []
    for verso in range(2, len(body), 2):               # page numbers; body[verso - 1] is the verso, body[verso] its recto
        recto = verso + 1
        if recto <= front or recto == first_blank:
            continue
        v, r = body[verso - 1], body[verso]
        if v == 0 and r >= least:
            out.append(verso)
        elif r == 0 and v >= least:
            out.append(recto)
    return out


def book_files(path):
    """(name, bytes reader) for every book PDF in a folder or a zip."""
    is_book = lambda n: n.endswith(".pdf") and ".cover." not in n and not re.search(r"\.vol\d+\.pdf$", n)
    if zipfile.is_zipfile(path):
        zf = zipfile.ZipFile(path)
        return [(os.path.basename(n), (lambda n=n: zf.open(n).read())) for n in zf.namelist() if is_book(n)]
    return [(n, (lambda n=n: open(os.path.join(path, n), "rb").read())) for n in sorted(os.listdir(path)) if is_book(n)]


def scan(item, front):
    name, read = item
    p = subprocess.run(["pdftotext", "-layout", "-", "-"], input=read(), capture_output=True)
    counts = [page_words(pg) for pg in p.stdout.decode("utf-8", "replace").split("\f")]
    return name, len(counts), blank_facing(counts, front)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path"); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--front", type=int, default=5)
    a = ap.parse_args(argv)
    items = book_files(a.path)
    bad, pages, blanks = 0, 0, 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for name, n, blank in ex.map(lambda it: scan(it, a.front), items):
            pages += n
            if blank:
                bad += 1; blanks += len(blank)
                print(f"{name}: {len(blank)} blank facing page(s) of {n}, first at {blank[:6]}")
    print(f"{len(items)} books, {pages} pages; {bad} book(s) with blank facing pages, {blanks} such pages")
    print("OK: no page faces a blank one" if not bad else f"{bad} book(s) to look at")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
