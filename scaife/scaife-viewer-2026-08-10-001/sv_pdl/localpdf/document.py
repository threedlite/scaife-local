"""The data a build hands to the template: `passages.json` (one record per unit of
alignment with the words of each side, the headings above it, the translation's notes
set as footnotes and whether it opens a division) and the front-matter fields, plus a
build report. Python decides no page break:
the template packs the spreads (typst/edition.typ)."""
import datetime
import hashlib
import json
import os
import shutil

from django.conf import settings

from scaife_viewer.core import cts
from scaife_viewer.core.cts import default_resolver

from . import align, header, markup

TEMPLATE = os.path.join(os.path.dirname(__file__), "typst", "edition.typ")
COVER_TEMPLATE = os.path.join(os.path.dirname(__file__), "typst", "cover.typ")
BUILD_FILES = ("markup.py", "align.py", "header.py", "document.py", "printrules.py", "build.py",
               os.path.join("typst", "edition.typ"), os.path.join("typst", "cover.typ"), os.path.join("..", "tei.xsl"))


def build_version():
    """The build code's fingerprint: the files that decide what a PDF holds (how the words are
    taken, aligned and set). Part of the cache key and recorded in every report as `builder`, so
    a change to any of them makes every PDF stale by itself: the next request builds it afresh and
    `build_pdfs --update` (collect.up_to_date) replaces the copy in a hand-over set."""
    h = hashlib.sha256()
    for name in BUILD_FILES:
        with open(os.path.join(os.path.dirname(__file__), name), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


TEMPLATE_VERSION = build_version()
NOTE_MAX_CHARS = 1000        # a translation's note longer than this is commentary, not a footnote: left out and counted
UNIT_NOTES_MAX_CHARS = 2500  # and so is what exceeds this over one passage's notes together
LANG_NAMES = {"grc": "Greek", "lat": "Latin", "ara": "Arabic", "eng": "English", "heb": "Hebrew", "syc": "Syriac", "ger": "German", "fre": "French"}


def text_for(urn):
    """A version-level URN -> the resolver's Text, or a ValueError naming the problem."""
    u = cts.URN(urn)
    if u.reference is not None:
        raise ValueError("whole works only: give the edition's URN without a passage reference")
    c = cts.collection(str(u))
    if not isinstance(c, cts.Text):
        raise ValueError(f"{urn} is not an edition or translation")
    return c


def version_label(text):
    return str(text.urn).split(".")[-1]


def names(text):
    """(author label, work label) from the collection tree."""
    anc = list(text.ancestors())
    author = anc[0].label if anc else ""
    work = anc[1].label if len(anc) > 1 else text.label
    return author, work


def labels_for(text, depth, hdr):
    """One label per level: the scheme's level name, else the divisions' subtype at that level, else
    "part". When the scheme stops above the text's divisions (align.descend: `depth` deeper than the
    scheme) the subtypes name every level, since the declaration is then known to misname them."""
    cited = align.citation_names(text)[:depth]
    subs = hdr["subtypes"]
    if len(cited) < depth: cited = [""] * depth
    return [n or (subs[i] if i < len(subs) else "") or "part" for i, n in enumerate(cited)]


def footnotes(words, notes):
    """The translation side: its notes (a translator's notes; the kit's uncertainty notes) are
    footnotes, their marks kept in the words and renumbered to the notes kept; a note over
    NOTE_MAX_CHARS, or beyond UNIT_NOTES_MAX_CHARS in one passage, is left out, its mark
    removed. Returns (words, notes kept, number left out)."""
    kept, idx, total = [], {}, 0
    for k, n in enumerate(notes):
        if len(n) <= NOTE_MAX_CHARS and total + len(n) <= UNIT_NOTES_MAX_CHARS:
            idx[k] = len(kept)
            kept.append(n)
            total += len(n)
    def sub(m):
        k = int(m.group(1))
        return f"{markup.NOTE_MARK}{idx[k]}{markup.NOTE_MARK}" if k in idx else ""
    words = [w for w in (markup.MARK_RE.sub(sub, w) if markup.NOTE_MARK in w else w for w in words) if w]
    return words, kept, len(notes) - len(kept)


def no_notes(words, notes, facing=()):
    """The source side: an edition's notes are its apparatus and commentary (the Suda's file holds
    34,000), which the reader opens on click; left out, their marks removed, and counted. A passage
    whose every word is inside its notes holds either a text its encoder wrapped in note tags
    (First1K's *Parts of Animals* 4.12, the whole chapter in two `note` elements) or apparatus of
    something the edition does not give as text (the Almagest's tables are page images with their
    collation in margin notes; a chapter of which only the heading and the testimonia survive). The
    translation tells them apart: the kit translated the wrapped chapter as text and set nothing of
    a table beyond its heading. So `facing`, the translation's words for the passage, decides: with
    words facing, at least a third as many as the notes hold (a translation is never much shorter
    than its text; a heading the kit set as a paragraph is not a translation of 150 words of
    testimonia), the notes are the passage's text, set as words; otherwise they stay out like any
    apparatus. Returns (words, notes kept, notes left out, whether the notes became the text)."""
    kept = [w for w in (markup.MARK_RE.sub("", w) if markup.NOTE_MARK in w else w for w in words) if w]
    if not kept and notes and facing:
        text = " ".join(n for n in notes if n)
        if text.strip() and len(facing) * 3 >= len(text.split()):
            return markup.breakable_words(markup.breakable_runs(markup.breakable_dots(text))).split(), [], 0, True
    return kept, [], len(notes), False


def build_data(left, right=None, page=None):
    resolver = default_resolver()
    hl = header.read(left.metadata.path)
    hr = header.read(right.metadata.path) if right is not None else None
    ldepth = len(align.citation_names(left))
    rdepth = len(align.citation_names(right)) if right is not None else 0
    rl = markup.render_edition(left.metadata.path)
    rr = markup.render_edition(right.metadata.path) if right is not None else {}
    rl, uncited_l_parts = align.rekey_uncited(rl, align.leaf_refs(left, ldepth, resolver))                   # a numbered division the scheme skips
    rr, uncited_r_parts = align.rekey_uncited(rr, align.leaf_refs(right, rdepth, resolver)) if right is not None else (rr, 0)
    lrefs, undeclared_l = align.descend(align.leaf_refs(left, ldepth, resolver), rl)
    rrefs, undeclared_r = align.descend(align.leaf_refs(right, rdepth, resolver), rr) if right is not None else ([], [])
    lrefs, folded_up_l = align.ascend(lrefs, rl)                                                         # leaves the reader renders no passage of
    rrefs, folded_up_r = align.ascend(rrefs, rr) if right is not None else ([], [])
    ldepth, rdepth = max(ldepth, align.deepest(lrefs)), max(rdepth, align.deepest(rrefs))   # a scheme that stops above its divisions reaches as deep as they do
    depth = min(ldepth, rdepth) if right is not None else ldepth
    lrefs, uncited_l = align.extend_refs(lrefs, rl, ldepth, align.leaf_refs(left, 1, resolver))
    rrefs, uncited_r = align.extend_refs(rrefs, rr, rdepth, align.leaf_refs(right, 1, resolver)) if right is not None else ([], [])
    us, dropped = align.units_and_dropped(lrefs, rrefs, depth)
    us, covered = align.fold_covered(us, {r: leaf["covers"] for r, leaf in rr.items() if leaf.get("covers")}, depth)
    us, shallow = align.fold_shallow(us, depth)
    us, back_matter = align.drop_under(us, markup.back_matter_refs(left.metadata.path))   # the editor's index, sigla, addenda, collation: not the author's, left out as the kit leaves them out
    units, foot, left_out, pbs, missing_right, unowed_right, notes_as_text = [], 0, 0, 0, [], [], []
    for u in us:
        s = markup.unit_words(u.left, rl, ldepth > depth, lines=u.folded)
        t = markup.unit_words(u.right, rr, rdepth > depth) if right is not None else {"words": [], "heads": [], "pbs": [], "notes": []}
        tw, tn, to = footnotes(t["words"], t["notes"])
        sw, sn, so, from_notes = no_notes(s["words"], s["notes"], facing=tw)   # the translation's words decide
        if from_notes:
            notes_as_text.append(u.ref)
        # a side that has the passage but no words (a figure, a hidden line) is blank; one that lacks the
        # passage gets the dash, unless the passage owes nothing (struck out whole by the editor, wordless)
        sw = sw or ([markup.NONE_MARK] if u.left else [])
        if right is not None and not u.right:
            (missing_right if s["owed"] else unowed_right).append(u.ref)
        tw = tw or ([markup.NONE_MARK] if u.right or (right is not None and not s["owed"]) else [])
        foot += len(tn)
        left_out += so + to
        pbs += len(s["pbs"]) + len(t["pbs"])
        units.append({"ref": u.ref, "path": u.path, "src": sw, "tgt": tw, "notes_src": sn, "notes_tgt": tn,
                      "heads_src": s["heads"], "heads_tgt": t["heads"], "book_start": u.book_start})
    author, work = names(left)
    title_en, author_en = header.english_names(hr, header.work_title_en(left.metadata.path), (work, author))
    meta = {
        "title": title_en, "author": author_en,
        "orig_title": work if work != title_en else "", "orig_author": author if author != author_en else "",
        "src_lang": left.lang or hl["lang"], "tgt_lang": (right.lang or hr["lang"]) if right is not None else "",
        "src_lang_name": LANG_NAMES.get(left.lang or hl["lang"], left.human_lang),
        "tgt_lang_name": LANG_NAMES.get(right.lang or hr["lang"], right.human_lang) if right is not None else "",
        "src_label": version_label(left), "tgt_label": version_label(right) if right is not None else "",
        "src_urn": str(left.urn), "tgt_urn": str(right.urn) if right is not None else "",
        "src_source": hl["source"], "tgt_source": hr["source"] if hr else "",
        "src_licence": hl["licence"], "tgt_licence": hr["licence"] if hr else "",
        "translator": hr["translator"] if hr else "",
        "quality": hr["quality"] if hr else "", "project": hr["project"] if hr else "",
        "labels": labels_for(left, depth, hl),
        "generated": datetime.date.today().isoformat(),
        "page": page or settings.PDF_PAGE,
        "bilingual": right is not None,
    }
    report = {
        "units": len(units), "depth": depth, "labels": meta["labels"],
        "missing_left": [u.ref for u in us if not u.left], "missing_right": missing_right, "unowed_right": unowed_right,
        "covered_right": covered, "undeclared_left": undeclared_l, "undeclared_right": undeclared_r, "uncited_left": uncited_l, "uncited_right": uncited_r, "folded_shallow": shallow,
        "uncited_above_left": uncited_l_parts, "uncited_above_right": uncited_r_parts, "folded_up_left": folded_up_l, "folded_up_right": folded_up_r,
        "divisions_left_only": dropped["left"], "divisions_right_only": dropped["right"], "back_matter_left": back_matter,
        "footnotes": foot, "notes_left_out": left_out, "notes_as_text": notes_as_text, "print_page_breaks": pbs,
        "source_words": sum(markup.count(u["src"]) for u in units), "translation_words": sum(markup.count(u["tgt"]) for u in units),
        "builder": TEMPLATE_VERSION,
    }
    return {"meta": meta, "units": units}, report


def write(build_dir, data):
    with open(os.path.join(build_dir, "passages.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    shutil.copy(TEMPLATE, os.path.join(build_dir, "edition.typ"))


def write_cover(build_dir, cover):
    with open(os.path.join(build_dir, "cover.json"), "w", encoding="utf-8") as f:
        json.dump(cover, f, ensure_ascii=False)
    shutil.copy(COVER_TEMPLATE, os.path.join(build_dir, "cover.typ"))


def file_name(left, right, output, volume=None):
    """`<work>.<edition>+<translation>.pdf`; `.sheets.pdf` for the home-printing sheets, `.cover.pdf`
    for the print cover, `.vol<n>` before the extension for a volume of a long book."""
    work = ".".join(str(left.urn).split(":")[-1].split(".")[:2])
    name = f"{work}.{version_label(left)}" + (f"+{version_label(right)}" if right is not None else "")
    name += f".vol{volume}" if volume else ""
    return name + {"sheets": ".sheets", "cover": ".cover"}.get(output, "") + ".pdf"
