"""From the reader's rendering of an edition (sv_pdl/tei.xsl, the same HTML the reader shows)
to the words the template sets, one passage at a time.

The whole edition is transformed once (`TEIRenderer` over the parsed file), which is seconds
for the largest files, instead of one resolver call per passage. In the HTML every citable
passage is a `<text-part class="... leaf" reference="1.1.3">`; inside it the stylesheet has
already produced the editorial marks the reader shows (`[…]` for `supplied`, `⋯` for `gap`,
`unclear` as plain text). Three things are lifted out before the words are taken:

- `div.head` (a TEI `<head>`, the Muqaddimah's chapter titles; also a `p` or `ab` holding only a
  `title`, which the stylesheet renders as a head because the translate_kit reads it as a heading)
  becomes a heading set above the passage; a head on a division above the leaf goes to its first leaf;
- `div.pb` (a page break of the print edition) is recorded by number and dropped;
- `a.note` (a note the reader opens on click: its text is in the popover attribute) is taken
  out as the leaf's note k, and a mark NOTE_MARK k NOTE_MARK is left in the word before it,
  so the template can set a footnote number there; document.py decides which notes become
  footnotes and strips the marks of the rest.

`del` (text the edition's editor struck out) appears as the reader shows it, in braces
(`span.del`, the stylesheet's mark); `add` has no template, so its text appears as it is.
Words are whitespace-separated tokens of the remaining text; a token that starts with
CHILD_MARK is the number of a leaf set inline on the deeper side (align.Unit).

A passage is `owed` a counterpart when it has a word of the edition's own text: outside a
`del`, outside anything the encoder tagged as another language (`lang` on a part or a `foreign`
span, carried from `xml:lang` by the stylesheet) and in the edition's own script (`edition_script`:
a Greek letter for an edition in Greek, any letter otherwise; the language is the edition
division's `xml:lang`, else the text's, else the header's first `language`), and when the
passage is not the editor's paragraph in another script (ten or more words without a letter of
the edition's script and four times as many as those with one: a Latin note with Greek
quotations, an OCR'd Latin page), the rule the translate_kit reads such paragraphs by. One the
editor struck out whole, one without words (a hidden placeholder line, a section that is a
figure), or one whose words are all the editor's (a Latin source reference "= Stob. 4. 7", a
lacuna note "[desunt versus tres]", a Latin preface, dots standing for lost letters) owes nothing: the book sets nothing against it (document.py writes NONE_MARK as the facing
side's one token, which the template sets as nothing) instead of the dash that marks a
passage the other edition lacks, and the report lists it apart from the missing ones.

What is a passage: a `text-part` with a reference and no referenced part inside it, whatever
class the stylesheet gave it; and a division's own text outside its referenced parts (`remainder`:
the lines inside a speech or a line group that the edition's citation pattern does not descend
into, which the reader shows under the poem; the translate_kit, which follows the scheme, serves
their English under the poem's reference too), keyed by the division's reference and placed where
its first word stands, so nothing the reader shows is left out of the book. An unreferenced line
among referenced siblings (an exclamation the editor did not count) is set with the referenced
line before it, or, when it opens the group, with the first after it (`unnumbered_after`,
`unnumbered_before`), not in the remainder. The stylesheet calls a part a leaf only when no division and no
verse line is inside it, so a prose section quoting one line of verse (an unreferenced `l`)
is not a leaf to it, and taking only `leaf` parts would drop the section's words; a part with
referenced parts inside is a division, whose heads go to its first passage.

Every lookup `leaves` makes is built once for the whole document (the passages as a set, the
uncounted lines by reference): a large edition has thousands of passages, and a scan of the
document per passage made the build of one take minutes instead of seconds.

Two more things are kept, which `text_content()` would lose: a line break (`<br>`: a TEI `lb` inside a
verse line, a line group or a heading; the stylesheet renders an edition's `lb` in prose as a newline, a
space to the reader, since it is the printed line end and not the author's layout) becomes the token
LINE_MARK, which the template sets as a line break, so a label on its own line stays so; a Greek word
the edition broke with a hyphen at such a line end, or at a line end of the file, is joined again
(HYPHEN_BREAK), as the translate_kit joins it before translating, so the two sides count the same words, and
an editor's footnote mark set with a closing parenthesis in a Greek edition's text goes as the kit drops it
(`paren_marks`); a speaker label (`span.speaker`, TEI `speaker`) becomes the name with a colon on
a line of its own (a trailing full stop replaced by the colon), inside the passage it opens or,
when the stylesheet sets it before the line (a verse drama's `sp` around an `l`), at the head of
the next passage. Both sides of a drama then carry the labels the same way the translate_kit
writes them. A quoted verse line inside a passage (an unreferenced part) stands on a line of
its own, and no word runs across a block's edge. Breaks never double, open or close a passage.

A passage's `covers` is the list of references its `corresp` names (the translate_kit writes the
CTS URNs of the source passages one English passage renders when a speech came out in fewer lines
than it has): the passage part after the URN's last colon; empty when the part has none.
"""
import copy
import re

import lxml.html
from lxml import etree

CHILD_MARK = ""       # private-use character: "a child number follows", never in a text
NOTE_MARK = ""        # private-use character: NOTE_MARK k NOTE_MARK inside a token marks the passage's note k at that point
LINE_MARK = ""        # private-use character: a line break here (the template sets one; never counted as a word)
NONE_MARK = "\ue003"        # private-use character: the side has this passage but sets no words (nothing is owed); the template sets nothing, not the dash of a missing passage
MARK_RE = re.compile(f"{NOTE_MARK}(\\d+){NOTE_MARK}")
SPEAKER_XPATH = ".//span[contains(concat(' ', normalize-space(@class), ' '), ' speaker ')]"
OWED_XPATH = ".//t[@t='w'][not(ancestor::span[contains(concat(' ', normalize-space(@class), ' '), ' del ')])]"   # a word the editor did not strike out
OWN_LANG_XPATH = OWED_XPATH + "[not(ancestor::*[@lang][@lang != $lang])]"   # ... and not tagged as another language than the edition's
GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")   # a letter of the Greek script
_GL = r"[\u0370-\u03ff\u1f00-\u1fff]"
MARK_PAREN = re.compile(rf"(?:(?<={_GL})|(?<={_GL}[,.;·:’]))\s*[1-9]\d?\)|^\s*[1-9]\d?\)\s*(?={_GL})")   # "… λόγων 3) ἔφη", "… ἦλθεν.1) ὅτι", a passage's "4) Τότε": a footnote mark set with a closing parenthesis
HYPHEN_BREAK = re.compile(r"([\u0370-\u03ff\u1f00-\u1fff])[-\u2010\u00ad][ \t]*\n\s*(?=[\u0370-\u03ff\u1f00-\u1fff])")   # a Greek word broken with a hyphen at a printed line end: the hyphen and the break go
ANY_LETTER = re.compile(r"[^\W\d_]")
TEI_NS = "{http://www.tei-c.org/ns/1.0}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def paren_marks(s):
    """A footnote mark set as a number of one or two digits with a closing parenthesis, after a Greek word or
    its punctuation or opening the passage: the 19th-century printer's footnote reference, whose footnote the
    reader does not show (588 in 26 served OGA editions, 316 in the 1871 Zonaras *Argumenta*). The mark goes,
    as the translate_kit drops it before translating (its `_paren_marks`, the same expression); a number closing
    a parenthesis opened earlier in the passage ("(ὁρᾶτε 2)") is that parenthesis's and stays."""
    def sub(m):
        if _inside_paren(s[:m.start()]): return m.group(0)
        return " " if re.match(_GL, s[m.end():m.end() + 1]) else ""
    return MARK_PAREN.sub(sub, s)


def _inside_paren(before):
    depth = 0
    for ch in before:
        if ch == "(": depth += 1
        elif ch == ")" and depth: depth -= 1
    return depth > 0


def render_edition(path):
    """The reader's HTML of a whole edition file -> {leaf reference: {"words", "heads", "pbs", "notes"}}."""
    from scaife_viewer.core.cts.passage import TEIRenderer
    tei = etree.parse(path)
    html = TEIRenderer(tei).render()
    lang = edition_language(tei)
    return leaves(html, edition_script(lang), lang)


BACK_LABEL = re.compile(r"^(?:ind(?:ex|ices)\w*|addenda\w*|corrigenda\w*|corrections?|errata|sigla|conspectus\w*)$", re.I)
BACK_HEAD = re.compile(r"\b(?:INDEX|INDICES|ADDENDA|CORRIGENDA|ERRATA|SIGLA|CONSPECTUS|LOCI|AUCTORES|AUCTORUM|NOMINA|VARIETAS\s+LECTIONIS)\b")
LATIN_LOOKALIKES = str.maketrans("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ", "ABEZHIKMNOPTYX")   # Greek capitals an OCR sets for the Latin ones of a Latin heading
GREEK_WORD = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]+")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def back_matter_refs(path):
    """The references of the edition's own back matter cited as divisions of the work, which the book
    leaves out as the translate_kit leaves them out of the translation (its sources.py rule): an index of
    words, names or passages, addenda and corrigenda, a list of sigla, a conspectus of the manuscripts,
    the editor's collation of another witness ("SUPPLEMENTUM ET VARIETAS LECTIONIS"), told by the
    division's `n` or `subtype` (`index1`, `addenda`, `sigla`) or by a heading in Latin with no Greek word
    (an OCR's Greek capitals in it read as Latin). Nothing in such a division is the author's, so its
    subdivisions go with it. A work's own table of contents stays: an index division written in Greek
    that stands before cited text of its parent. Returns the dotted references (the `n` path below the
    edition division), top divisions only."""
    root = etree.parse(path).getroot()
    out = []
    def walk(div, prefix):
        for c in div:
            if c.tag != f"{TEI_NS}div" or c.get("type") not in (None, "textpart") or not c.get("n"): continue
            ref = prefix + [c.get("n")]
            if _back_matter(c, div): out.append(".".join(ref))
            else: walk(c, ref)
    for ed in root.iter(f"{TEI_NS}div"):
        if ed.get("type") == "edition" or (ed.get("n") or "").startswith("urn:cts:"):
            walk(ed, [])
    return out


def _back_matter(div, parent):
    m = BACK_LABEL.match(div.get("n") or "") or BACK_LABEL.match(div.get("subtype") or "")
    label = m.group(0) if m else ""
    h = next((c for c in div if c.tag == f"{TEI_NS}head"), None)
    head = "".join(h.itertext()).translate(LATIN_LOOKALIKES) if h is not None else ""
    headed = bool(head) and not GREEK_WORD.search(head) and bool(BACK_HEAD.search(head))
    if not (label or headed): return False
    index = bool(re.match(r"^ind(?:ex|ices)", label, re.I)) or (not label and bool(re.search(r"\b(?:INDEX|INDICES)\b", head)))
    if index and _own_contents(div, parent): return False
    return True


def _own_contents(div, parent):
    """An index division that is the work's own table of contents: cited text of its parent follows it
    (a later sibling division with a reference that is not back matter itself) and it is written in Greek."""
    sibs = list(parent); later = sibs[sibs.index(div) + 1:]
    if not any(s.tag == f"{TEI_NS}div" and s.get("n") and s.get("type") in (None, "textpart") and not _back_matter(s, parent) for s in later):
        return False
    t = "".join(div.itertext())
    return len(GREEK_WORD.findall(t)) > len(LATIN_WORD.findall(t))


def edition_language(tei):
    """The edition's language code: the edition division's `xml:lang`, else the text's, else the first
    `language` of the header; None when none is declared."""
    root = tei.getroot()
    lang = next((el.get(XML_LANG) for el in root.iter(f"{TEI_NS}div") if el.get("type") in ("edition", "translation") and el.get(XML_LANG)), None)
    lang = lang or next((el.get(XML_LANG) for el in root.iter(f"{TEI_NS}text") if el.get(XML_LANG)), None)
    return lang or next((el.get("ident") for el in root.iter(f"{TEI_NS}language") if el.get("ident")), None)


def edition_script(lang):
    """The pattern of a letter in the edition's own script: Greek letters for a language code of Greek,
    any letter otherwise, so an editor's Latin inside a Greek edition owes no translation."""
    return GREEK if (lang or "").split("-")[0].lower() in ("grc", "el", "ell", "gre") else ANY_LETTER


def owed(part, script, lang):
    """Whether the passage owes a counterpart (see the module docstring): a word of the edition's own
    text, and not the editor's paragraph in another script."""
    words = [t.text_content() for t in (part.xpath(OWN_LANG_XPATH, lang=lang) if lang else part.xpath(OWED_XPATH))]
    own = sum(1 for w in words if script.search(w))
    other = sum(1 for w in words if ANY_LETTER.search(w) and not script.search(w))
    return own > 0 and not (other >= 10 and other >= 4 * own)


def note_text(a):
    """The note's text: the stylesheet puts its rendering in the popover attribute
    ({content: `…`, trigger: 'click'}) and only "[*]" in the anchor."""
    v = a.get("v-popover:bottom") or ""
    i, j = v.find("`"), v.rfind("`")
    inner = v[i + 1:j].strip() if 0 <= i < j else ""
    if inner:
        return norm(lxml.html.fromstring(f"<div>{inner}</div>").text_content())
    return norm(a.text_content()) if 0 > i else ""


def speaker_label(span):
    """A speaker's name as a label: with a colon (a trailing full stop replaced), or empty."""
    name = norm(span.text_content()).rstrip(".")
    return name if not name or name.endswith(":") else name + ":"


def in_passage(el, passages):
    """The element is inside a passage (a referenced part with no referenced part inside it; `passages`
    is the set of them, found once)."""
    anc = el.xpath("ancestor::text-part[@reference][1]")
    return bool(anc) and anc[0] in passages


def leaves(html, script=ANY_LETTER, lang=None):
    doc = lxml.html.fromstring(f"<div>{html}</div>")
    pos = {el: i for i, el in enumerate(doc.iter())}
    items = []                                             # (document position, kind, element, reference)
    parts = [p for p in doc.iter() if p.tag == "text-part" and p.get("reference") is not None]
    if not parts:                                          # no referenced part at all (a scheme citing `seg` inside one `p`, which the
        doc.set("reference", ""); parts = [doc]            # stylesheet does not render as parts): the whole text is one passage, "", that
    passages = {p for p in parts if not p.xpath(".//text-part[@reference]")}   # every leaf of the scheme folds up to (align.ascend)
    before, after = {}, {}                                 # reference -> its uncounted lines, found once for the whole document
    for part in passages:                                  # first, so a division's remainder knows them
        ref = part.get("reference")
        for extra in unnumbered_after(part):               # an uncounted line under it (an exclamation the editor did not number)
            extra.set("extra-of", ref); after.setdefault(ref, []).append(extra)
        for extra in unnumbered_before(part):              # one opening its group before it (the exclamation that opens a speech)
            extra.set("extra-before", ref); before.setdefault(ref, []).append(extra)
    for part in parts:
        ref = part.get("reference")
        if part in passages:
            items.append((pos[part], "passage", part, ref))
        else:                                              # a division: its heads go to its first passage
            items.append((pos[part], "division", part, ref))
            rem, at = remainder(part, pos)
            if rem is not None:                            # its own text outside the cited parts: a passage of its own
                items.append((at, "passage", rem, ref))
    for sp in doc.xpath(SPEAKER_XPATH):                      # set before the line it opens: labels the next passage
        if not in_passage(sp, passages):
            items.append((pos[sp], "speaker", sp, None))
    out, pending_heads, pending_speakers = {}, {}, []
    for _, kind, part, ref in sorted(items, key=lambda x: x[0]):
        if kind == "speaker":
            pending_speakers.append(speaker_label(part))
            continue
        if kind == "division":
            heads = [norm(h.text_content()) for h in part.xpath("./div[@class='head']")]
            if heads:
                pending_heads[ref] = heads
            continue
        heads = []
        for prefix, hs in list(pending_heads.items()):
            if ref == prefix or ref.startswith(prefix + "."):
                heads += hs
                del pending_heads[prefix]
        heads += [norm(h.text_content()) for h in part.xpath(".//div[@class='head']")]
        for h in part.xpath(".//div[@class='head']"):
            h.drop_tree()
        pbs = [norm(p.text_content()) for p in part.xpath(".//div[@class='pb']")]
        for p in part.xpath(".//div[@class='pb'] | .//div[@class='milestone']"):
            p.drop_tree()
        for sp in part.xpath(SPEAKER_XPATH):           # a label inside the passage: its own line
            label = speaker_label(sp)
            for c in list(sp):
                sp.remove(c)
            sp.text = f" {label} {LINE_MARK} " if label else " "
        is_owed = owed(part, script, lang)             # a word of the edition's own text: a counterpart is owed
        for br in part.xpath(".//br"):
            br.tail = f" {LINE_MARK} " + (br.tail or "")
        for el in part.xpath(".//p | .//div | .//text-part"):   # blocks: a word never runs across their edges
            line = f" {LINE_MARK} " if el.tag == "text-part" else " "   # an unreferenced line inside (a quoted verse) stands on its own
            el.text = line + (el.text or "")
            el.tail = line + (el.tail or "")
        notes = []
        for k, n in enumerate(part.xpath(".//a[@class='note']")):
            notes.append(note_text(n))
            n.tail = f" {NOTE_MARK}{k}{NOTE_MARK}" + (n.tail or "")   # its own token for now, joined to the word before it below
            n.drop_tree()
        words = []
        text = ("".join(x.text_content() + f" {LINE_MARK} " for x in before.get(ref, [])) + part.text_content()
                + "".join(f" {LINE_MARK} " + x.text_content() for x in after.get(ref, []))).translate(GLYPHS)
        text = HYPHEN_BREAK.sub(r"\1", text)
        if lang == "grc":
            text = paren_marks(text)                   # an editor's footnote mark in a Greek edition's text
        text = breakable_words(breakable_runs(breakable_dots(text)))
        for t in text.split():
            if t.startswith(NOTE_MARK) and words:
                words[-1] += t
            else:
                words.append(t)
        words = [w for label in pending_speakers if label for w in (label, LINE_MARK)] + words
        pending_speakers = []
        words = [w for i, w in enumerate(words) if w != LINE_MARK or (i and words[i - 1] != LINE_MARK)]   # one break at a time
        while words and words[-1] == LINE_MARK:
            words.pop()
        if words and words[0] == LINE_MARK:
            words.pop(0)
        covers = [u.rsplit(":", 1)[-1] for u in (part.get("corresp") or "").split()]
        out[ref] = {"words": words, "heads": [h for h in heads if h], "pbs": pbs, "notes": notes, "covers": covers, "owed": is_owed}
    return out


def remainder(part, pos):
    """A division's own text outside its referenced parts (the lines inside a speech or a line group
    that the edition's citation pattern does not descend into, which the reader shows under the poem):
    a copy of the division without those parts and its heads, and the document position of its first
    word, where the passage is placed; (None, None) when no word lies outside them. A speaker set
    there labels the next passage as elsewhere (`leaves`), so the copy is without the speakers too."""
    inside = set()                                       # what is not the division's own text: its cited parts and their
    for rp in part.xpath(".//text-part[@reference] | .//text-part[@extra-of] | .//text-part[@extra-before] | .//div[@class='head'] | .//div[@class='pb'] | .//div[@class='milestone'] | .//a[@class='note'] | " + SPEAKER_XPATH):
        inside.update(rp.iter())                         # uncounted lines, heads, page breaks, milestones, notes and speaker labels
    first = next((el for el in part.iter() if el is not part and el not in inside and el.tag == "t" and el.get("t") == "w"), None)
    if first is None:
        return None, None
    rem = copy.deepcopy(part)
    for el in rem.xpath(".//text-part[@reference] | .//text-part[@extra-of] | .//text-part[@extra-before] | ./div[@class='head'] | " + SPEAKER_XPATH):
        el.drop_tree()
    return rem, pos[first]


def unnumbered_after(part):
    """The unreferenced lines that follow a referenced one among its siblings, up to the next referenced
    sibling: a line the editor did not count (an exclamation, an extra-metrical line) is set under the
    counted line before it, as the print edition sets it. A group with no counted line is the
    division's own text (`remainder`). A sibling that holds referenced parts is a division, not a
    line (Perseus's Euripides files open with an empty hidden line numbered 0, followed by the first
    episode's unnumbered division: the episode is not set under that line), and the run ends there."""
    out = []
    for sib in part.itersiblings():
        if sib.tag != "text-part":
            continue
        if sib.get("reference") is not None or sib.xpath(".//text-part[@reference]"):
            break
        out.append(sib)
    return out


def unnumbered_before(part):
    """The unreferenced lines before a referenced one among its siblings, back to the group's start,
    when no referenced sibling precedes them: the uncounted line that opens a speech goes with the
    first counted line of the speech, in document order."""
    out = []
    for sib in part.itersiblings(preceding=True):
        if sib.tag != "text-part":
            continue
        if sib.get("reference") is not None or sib.xpath(".//text-part[@reference]"):   # a referenced line, or a division: the run ends
            return []
        out.append(sib)
    return out[::-1]


# Brackets some editions set from the CJK block, which the text font lacks (they printed as nothing and
# their full-width advance pushed the line past the margin): the angle, corner and square brackets of
# the same meaning that the font has. Everything else outside the font falls back to the symbol fonts
# mounted beside it (README "PDF export").
# The fullwidth forms of the printable ASCII characters (U+FF01–FF5E: an encoder's East Asian keyboard's
# parenthesis, comma or letter) and the ideographic space have no glyph in the text fonts and an em-wide
# advance: Typst sets a box for the glyph and shrinks it at a line's end as CJK punctuation, so the word's
# box runs past the inside margin. They fold to their plain counterparts, which the fonts have.
WIDE = {chr(c): chr(c - 0xFEE0) for c in range(0xFF01, 0xFF5F)}
WIDE["\u3000"] = " "
GLYPHS = str.maketrans({**WIDE, "〈": "⟨", "〉": "⟩", "《": "⟪", "》": "⟫", "『": "⌜", "』": "⌝", "「": "⌜", "」": "⌝"})
# An editor's row of spaced dots for a lacuna (". . . . . .") has no line-break opportunity: Unicode line
# breaking (UAX 14, LB13) forbids a break before a full stop even after a space, so Typst sets the whole
# row on one line, past the margin. A zero-width space after each space inside a run of three or more
# dots allows the breaks; nothing is visible, and each dot stays a token.
DOTS = re.compile(r"\.(?: \.){2,}")


def breakable_dots(s):
    return DOTS.sub(lambda m: m.group(0).replace(" ", " \u200b"), s)


RUN = re.compile(r"([^\w\s])\1{7,}")                # eight or more of one symbol with nothing between: an encoder's row of hash signs, a rule of dashes or asterisks


def breakable_runs(s):
    """A run of one repeated symbol (150 hash signs on a line of their own in First1K's Hermogenes, a row of
    asterisks or dashes) has no break opportunity and would run past the margin on one line: a zero-width
    space after every fourth sign lets it wrap. Letters and digits are never touched, so a long number or a
    word stays whole; the type size never changes."""
    return RUN.sub(lambda m: "\u200b".join(m.group(0)[i:i + 4] for i in range(0, len(m.group(0)), 4)), s)


LONG_WORD = 30                                      # characters: a token this long or longer gets break opportunities (a line of this trim holds about 55)
LONG_WORD_STEP = 10                                 # a soft hyphen after every this many characters of such a token
COMBINING = re.compile(r"[\u0300-\u036f\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f]")
TOKEN = re.compile(r"\S+")


def breakable_words(s):
    """A token longer than a line can hold (Aristophanes' compound dish in the Ecclesiazusae, a corrupt run of
    words without spaces) has no break opportunity, and Typst, with no hyphenation patterns for Greek, sets it
    on one line past the inside margin. A token of LONG_WORD characters or more that carries no break of its
    own (no zero-width space, hyphen or soft hyphen) gets a soft hyphen after every LONG_WORD_STEP characters
    (never before a combining mark): it breaks at the margin with a hyphen where it must and is set whole where
    it fits; nothing else changes, and the type size never does."""
    def soften(m):
        t = m.group(0)
        if len(t) < LONG_WORD or "\u200b" in t or "-" in t or "\u00ad" in t:
            return t
        out, n = [], 0
        for i, ch in enumerate(t):
            if n and n % LONG_WORD_STEP == 0 and not COMBINING.match(ch) and i < len(t):
                out.append("\u00ad"); n = 0
            out.append(ch)
            if not COMBINING.match(ch):
                n += 1
        return "".join(out)
    return TOKEN.sub(soften, s)


def norm(s):
    return " ".join(s.split()).translate(GLYPHS)


def count(words):
    """The words among the tokens: a mark that only places a line break, or stands for nothing, is not a word."""
    return sum(1 for w in words if w not in (LINE_MARK, NONE_MARK))


def unit_words(leaf_refs, rendered, inline_numbers, lines=False):
    """The words of one side of a unit: its leaves in order, each leaf's own number set
    inline (CHILD_MARK + last part of the reference) when the side is deeper than the unit;
    the leaves' notes in one list, their marks renumbered to it. `lines`: each leaf on a line
    of its own (the verse lines a folded unit holds, align.fold_covered), not run together.
    `owed`: some leaf of the side owes a counterpart (see `leaves`)."""
    words, heads, pbs, notes, owed = [], [], [], [], False
    for ref in leaf_refs:
        leaf = rendered.get(ref)
        if leaf is None:
            continue
        if lines and words:
            words.append(LINE_MARK)
        if inline_numbers:
            words.append(CHILD_MARK + ref.split(".")[-1])
        base = len(notes)
        words += [MARK_RE.sub(lambda m: f"{NOTE_MARK}{int(m.group(1)) + base}{NOTE_MARK}", w) if NOTE_MARK in w else w for w in leaf["words"]]
        heads += leaf["heads"]
        pbs += leaf["pbs"]
        notes += leaf["notes"]
        owed = owed or leaf.get("owed", True)
    return {"words": words, "heads": heads, "pbs": pbs, "notes": notes, "owed": owed}
