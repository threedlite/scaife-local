"""Print-on-demand rules (Amazon KDP paperback, black ink on white paper, checked 2026-12-12 against
kdp.amazon.com help: "Set trim size, bleed, and margins", "Paperback submission guidelines", "Cover
guidelines"): the trim size, the inside margin that grows with the page count, the page-count limits,
the blank pages a short book may end with, and the cover's geometry; and over KDP's figures the rule
that no margin is ever under half an inch (MARGIN_MIN_IN): several print-on-demand services require
0.5 in all round, so every page keeps every piece of ink, the running head and the passage numbers
included, at least that far from the trim (the user's rule, 2026-12-22), and the build measures each
finished book against it (build.ink_margins_in, margin_faults). Everything here is a figure a printer
publishes or a rule derived from one; nothing is a guess about a particular book. Type sizes are never
changed to make anything fit (the user's rule): what does not fit breaks, moves or is left out."""
import math

TRIM_IN = {"half-letter": (5.5, 8.5), "a5": (148 / 25.4, 210 / 25.4)}   # KDP lists 5.5 × 8.5 in for the US store; A5 is a custom size there
MARGIN_MIN_IN = 0.5                     # the least any margin may be, ink to trim, on every side of every page (the print-on-demand services' common
                                        # rule; KDP's own 0.25 in is the loosest): the outer edge, the top above the running head, the bottom, and the inside
GUTTER_BANDS_IN = ((150, 0.375), (300, 0.5), (500, 0.625), (700, 0.75), (828, 0.875))   # KDP's inside margin by page count, never under MARGIN_MIN_IN
GUTTER_SAFETY_MM = 1.0                  # the text block's measured edge sits up to 0.7 mm inside the set margin (a hanging stop, the measurer's box)
NUM_COLUMN_MM = 6.0                     # the passage number's column in the outer margin, from the safe edge towards the text (four digits of 7.5 pt
                                        # type; a wider number breaks at its dots and dashes, then anywhere, by the template's rule)
NUM_GAP_MM = 2.0                        # between that column and the text
HEAD_ASCENT_MM = 5.0                    # the running head is raised this far above the text block
HEAD_BOX_MM = 4.0                       # the running head's line of 8.5 pt type is at most this tall
BOTTOM_MM = 18.0                        # under the text block; nothing is set there
MARGIN_TOLERANCE_IN = 0.01              # a measured margin this much under its rule is the measurer's rounding, not ink in the margin
MIN_PAGES, MAX_PAGES = 24, 828          # what KDP prints as one paperback
MAX_BLANK_END = 10                      # blank pages a book may end with (KDP: no more than 10 at the end, 4 elsewhere): the padding pages
PAD_TEXT = "This page intentionally left blank."   # carry this sentence, so none is blank and a book of any length is brought to MIN_PAGES (the user's rule, 2026-12-12)
WORDS_PER_PAGE = 500                    # both sides together, the first guess of a book's length (the OGA set measures 450–600)
FRONT_PAGES = 5                         # title, imprint, about, contents and the blank to an even page
VOLUME_FILL = 0.9                       # a volume is planned to this share of MAX_PAGES: the estimate from words errs by less
SPINE_IN_PER_PAGE = 0.002252            # white paper (cream: 0.0025)
BLEED_IN = 0.125                        # the cover extends this far beyond the trim on every side
SAFE_IN = MARGIN_MIN_IN                 # cover text keeps this far from the trim edge and from the spine folds
SPINE_TEXT_MIN_PAGES = 79               # KDP allows spine text from this page count
SPINE_TEXT_CLEAR_IN = 0.0625            # between spine text and the spine's edges
BARCODE_IN = (2.0, 1.2)                 # KDP's barcode box, lower right of the back cover, left white


def gutter_in(pages):
    """The inside margin for a book of `pages` pages: KDP's band (over MAX_PAGES: the widest), never under MARGIN_MIN_IN."""
    for limit, g in GUTTER_BANDS_IN:
        if pages <= limit:
            return max(g, MARGIN_MIN_IN)
    return max(GUTTER_BANDS_IN[-1][1], MARGIN_MIN_IN)


def gutter_mm(pages):
    return round(gutter_in(pages) * 25.4 + GUTTER_SAFETY_MM, 2)


def margins_mm(pages):
    """The page margins in millimetres for a book of `pages` pages, what the template sets (edition.typ reads
    `meta.margins`): `inside` and `outside` are equal, so the text block is centred on the page and a Greek
    verso does not sit against the spine while its English recto sits against the fore-edge (the user's rule,
    2026-12-22); each is the larger of the gutter the page count needs and the safe edge plus the passage
    number's column and its gap (the column lives in the outer margin; the inner holds the same width for the
    binding); `top` room for the running head to sit wholly outside the safe edge; `bottom` BOTTOM_MM; `edge`
    the safe edge itself (MARGIN_MIN_IN), where the number column begins; `num_gap` between the column and
    the text; `head_ascent` how far the running head is raised above the text block. All derived from the
    figures above, none chosen for a book."""
    edge = MARGIN_MIN_IN * 25.4
    side = max(gutter_mm(pages), round(edge + NUM_COLUMN_MM + NUM_GAP_MM, 2))
    return {"inside": side, "outside": side,
            "top": round(edge + HEAD_BOX_MM + HEAD_ASCENT_MM + GUTTER_SAFETY_MM, 2), "bottom": BOTTOM_MM,
            "edge": round(edge, 2), "num_gap": NUM_GAP_MM, "head_ascent": HEAD_ASCENT_MM}


def margin_faults(margins_in, gutter):
    """What a finished book's measured margins break: `margins_in` is {"inside", "outside", "top", "bottom"} in
    inches, the least distance from any ink to the trim over all its pages (build.ink_margins_in); every side
    must reach MARGIN_MIN_IN and the inside the book's gutter `gutter` (inches). [] when nothing is broken, or
    when nothing was measured (None)."""
    if not margins_in:
        return []
    faults = []
    for side in ("inside", "outside", "top", "bottom"):
        v = margins_in.get(side)
        need = max(MARGIN_MIN_IN, gutter or 0) if side == "inside" else MARGIN_MIN_IN
        if v is not None and v < need - MARGIN_TOLERANCE_IN:
            faults.append(f"{side} {v:.2f} in, under {need:g} in")
    return faults


def estimate_pages(words):
    return FRONT_PAGES + math.ceil(words / WORDS_PER_PAGE)


def pad_pages(pages):
    """Pages to add at the end so a short book reaches MIN_PAGES, each carrying PAD_TEXT (a page that
    says it is left blank is not a blank page, so KDP's limit of MAX_BLANK_END does not apply); 0 when
    none are needed."""
    return max(0, MIN_PAGES - pages)


def status(pages, padded=0, volumes=0, faults=()):
    """What the printer makes of a file of `pages` pages: printable, or why not; `faults` are its measured
    margins' breaches (margin_faults), which come first: a book with ink inside a margin is not printable."""
    if faults:
        return "ink inside the margin (" + "; ".join(faults) + "): not printable"
    if pages < MIN_PAGES:
        return f"under {MIN_PAGES} pages: not printable"
    if pages > MAX_PAGES:
        return f"over {MAX_PAGES} pages: printable as {volumes} volumes" if volumes else f"over {MAX_PAGES} pages: not printable in one volume"
    return f"printable ({padded} pages added, each marked as left blank)" if padded else "printable"


def plan_volumes(units, pages, max_pages=MAX_PAGES, books=False):
    """Split `units` (dicts with src, tgt, book_start) into volumes of about equal length, as few as
    keep each under `max_pages`, from the measured page count of the whole book: each unit's share of
    the text pages is its share of the words. Every cut falls before a division start (book) when the
    work has divisions, the one nearest the volume's share that keeps the volume under the cap; when
    no division start can (a division longer than a volume, or none left), the cut falls before the
    unit nearest the share. A plan with a volume over the cap is made again with one volume more.
    Returns [(first index, last index + 1)]; one volume when the book fits."""
    if pages <= max_pages or len(units) < 2:
        return [(0, len(units))]
    weights = [len(u["src"]) + len(u["tgt"]) for u in units]
    total = sum(weights) or 1
    cap = (max_pages * VOLUME_FILL - FRONT_PAGES) * total / max(1, pages - FRONT_PAGES)   # words a volume may hold
    before = [0]
    for w in weights:
        before.append(before[-1] + w)                     # before[i]: words before unit i
    for n in range(max(2, math.ceil(total / cap)), len(units) + 1):
        share = total / n
        out, start = [], 0
        for k in range(1, n):
            target = share * k
            fits = [i for i in range(start + 1, len(units)) if before[i] - before[start] <= cap]
            at_division = [i for i in fits if units[i].get("book_start")] if books else fits
            pool = at_division or fits or [start + 1]
            cut = min(pool, key=lambda i: abs(before[i] - target))
            out.append((start, cut))
            start = cut
        out.append((start, len(units)))
        if all(before[b] - before[a] <= cap for a, b in out):
            return out
    return [(i, i + 1) for i in range(len(units))]


def volume_label(units, labels, books):
    """'Book 3–7' (the top division's name and the range of its numbers) for a volume's units, or the
    range of passage references when the work has no top division."""
    name = (labels[0] if labels else "part").capitalize()
    first, last = units[0], units[-1]
    if books:
        a, b = first["path"][0], last["path"][0]
    else:
        a, b = first["ref"], last["ref"]
    if b != a:
        name = plural(name)                            # "Books 3–7", "Speeches 1–33"
    return f"{name} {a}" + (f"–{b}" if b != a else "")


def plural(name):
    """The English plural of a division name: -es after s, x, z, ch or sh ("speech" -> "speeches"),
    -ies for a consonant and y ("homily" -> "homilies"), else -s; a name already plural stays."""
    low = name.lower()
    if low.endswith("s") and not low.endswith("ss"):
        return name                                    # already plural ("Letters"), or a name in -s that takes no better form
    if low.endswith(("x", "z", "ch", "sh", "ss")):
        return name + "es"
    if low.endswith("y") and len(low) > 1 and low[-2] not in "aeiou":
        return name[:-1] + "ies"
    return name + "s"


def spine_in(pages):
    return round(pages * SPINE_IN_PER_PAGE, 4)


def cover_size_in(page, pages):
    """(width, height) of the one-page cover file: back, spine and front with bleed all round."""
    w, h = TRIM_IN[page]
    return round(2 * w + spine_in(pages) + 2 * BLEED_IN, 4), round(h + 2 * BLEED_IN, 4)
