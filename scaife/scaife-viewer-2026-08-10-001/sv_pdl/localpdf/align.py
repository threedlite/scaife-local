"""Which passages face which (PDF-EXPORT-PLAN.md §4.2).

The unit of alignment is the deepest citation level the two editions share, read from
their citation schemes, never assumed: section for a Perseus Greek edition and the kit's
translation of it (both `book / chapter / section`), chapter for Caesar's Latin
(`book / chapter / section`) with Perseus's English (`book / chapter`). A unit's content
on each side is the leaf references that fall under it, in order; on the deeper side
there are several, whose numbers the template sets inline.

What one side has and the other lacks is handled at two scales. A top-level division
(a book) that only one edition contains is left out of the pair and counted in the
report: Perseus splits a long work over several edition files by volume (Diodorus is
`perseus-grc4`, `-grc5` and `-grc6`), while the kit's one translation of it covers the
books it has finished, so pairing the translation with one volume would otherwise set
thousands of empty pages for the books the volume does not hold; the pair with each
volume is a book of what both contain. Inside a division both editions have, a unit
present on one side only is kept with the other side empty (a dash on the page), in the
left edition's order, a right-only unit placed after the last shared unit before it, so
a skipped passage or a lacuna is visible rather than closed up. A scheme with a single
level has one division: every unit is kept. Alignment is never repaired by guessing: the one
case closed up is the one the file states (`fold_covered`): a right-hand passage whose
`corresp` names the source passages it covers (the translate_kit serves a speech the model
rendered in fewer lines than it has under its first line, naming the rest) takes the units of
those passages, which would otherwise face a dash each, into its own, numbered as the range.

What the scheme cannot cite is still set (`extend_refs`): the reader's rendering gives every
cited part a reference whether or not the scheme's XPath reaches it (a direct-child pattern
`div[@n]/l[@n]` misses the lines inside a speech or a line group: 1,142 of Theocritus' 2,717
lines in Perseus's edition), and a division's own text outside its cited parts is a passage of
the division's reference (markup.remainder: the kit serves the English of such lines under the
poem). Those references join the scheme's at the leaf depth, in document order, when the
rendering agrees with the scheme on every reference the scheme has (an edition cited by
milestones does not: there the scheme alone counts). A passage cited above the leaf depth on one
side (the poem) then faces, as one unit numbered as the range, the other side's units under it
that it alone lacks (`fold_shallow`), instead of a dash for each line.

Pure functions over reference strings, so the tests need no resolver.
"""
from dataclasses import dataclass, field


@dataclass
class Unit:
    ref: str                       # the shared-depth reference, e.g. "1.1.3"
    path: list                     # its parts, ["1", "1", "3"]
    left: list = field(default_factory=list)    # leaf references of the left edition under it, in order
    right: list = field(default_factory=list)
    book_start: bool = False       # first unit of a top-level division: opens a fresh spread
    folded: bool = False           # holds the leaves of passages a right-hand passage covers (fold_covered): one line per leaf


def citation_names(text):
    """The level names of a text's citation scheme, top first; "" where the file gives none."""
    return [(c.name or "") for c in text.metadata.citation]


def shared_depth(left, right):
    return min(len(citation_names(left)), len(citation_names(right)))


def leaf_refs(text, depth, resolver):
    """The references at `depth` of `text`, in document order, as dotted strings."""
    return [str(r) for r in resolver.getReffs(str(text.urn), level=depth)]


def group(refs, depth):
    """Ordered mapping of shared-depth reference -> its leaf references."""
    out = {}
    for ref in refs:
        key = ".".join(ref.split(".")[:depth])
        out.setdefault(key, []).append(ref)
    return out


def units(left_refs, right_refs, depth):
    """The ordered units of the pair (see the module docstring). `units_and_dropped` also
    returns the divisions left out; this keeps the simple signature."""
    return units_and_dropped(left_refs, right_refs, depth)[0]


def units_and_dropped(left_refs, right_refs, depth):
    left, right = group(left_refs, depth), group(right_refs, depth)
    dropped = {"left": [], "right": []}
    if depth > 1 and left and right:
        ldiv = {k.split(".")[0] for k in left}
        rdiv = {k.split(".")[0] for k in right}
        dropped["left"] = sorted(ldiv - rdiv, key=lambda s: (len(s), s))
        dropped["right"] = sorted(rdiv - ldiv, key=lambda s: (len(s), s))
        left = {k: v for k, v in left.items() if k.split(".")[0] in rdiv}
        right = {k: v for k, v in right.items() if k.split(".")[0] in ldiv}
    order = list(left)
    seen = set(order)
    prev = None
    for key in right:
        if key in seen:
            prev = key
            continue
        top = key.split(".")[0]
        if prev is not None and prev.split(".")[0] == top:
            at = order.index(prev) + 1                     # after its predecessor in the same division
        else:                                              # opening a division: before that division's first unit
            at = next((i for i, k in enumerate(order) if k.split(".")[0] == top), order.index(prev) + 1 if prev is not None else 0)
            if at < len(order) and order[at] == top:
                at += 1                                    # after the division's own passage (cited at the division on that side)
        order.insert(at, key)
        seen.add(key)
        prev = key
    out, book = [], None
    for key in order:
        path = key.split(".")
        out.append(Unit(key, path, left.get(key, []), right.get(key, []), path[0] != book))
        book = path[0]
    return out, dropped


def descend(refs, rendered):
    """The scheme's leaf references with each one the rendering has no passage of, but has passages
    under (`ref.…`: the numbered divisions the stylesheet found inside an element the scheme declares as
    its leaf, a declaration shallower than the text: First1K's *De morbis* declares one level, "chapter",
    whose elements are the four books, each holding its chapters; the kit, which once followed such a
    declaration, now extends it the same way), replaced by those passages in document order. Returns
    (references, the references so replaced)."""
    under = {}
    for r in rendered:
        parts = r.split(".")
        for i in range(1, len(parts)): under.setdefault(".".join(parts[:i]), []).append(r)
    out, replaced = [], []
    for r in refs:
        if r not in rendered and under.get(r): out += under[r]; replaced.append(r)
        else: out.append(r)
    return out, replaced


def rekey_uncited(rendered, refs):
    """The rendering re-keyed by the scheme's references when a numbered division the scheme does not
    cite stands between the edition and the cited level: the reader's renderer builds a reference from
    every numbered ancestor ("1.I"), the scheme's resolver from its declared levels alone ("I"; Perseus's
    Appian fragments, a numbered chapter above the cited fragments, declared one level), so no leaf
    matched and the book had no words on either side. When no reference of `refs` is rendered and
    dropping the same number of leading parts from every rendered key of more parts yields them all,
    the keys are so shortened (the uncited division's own key goes with it), provided no two keys
    shorten to one: a scheme declared shallower than its text (First1K's *De morbis*: one level, whose
    elements are the books, each holding numbered chapters) also has none of its references rendered,
    but its chapters 1.1 and 2.1 would both become "1"; that shape is `descend`'s, and the rendering
    stays as given. Returns (rendering, parts dropped), the rendering as given and 0 when nothing
    calls for it."""
    if not refs or any(r in rendered for r in refs):
        return rendered, 0
    for k in range(1, 4):
        short, longer = {}, 0
        for key, leaf in rendered.items():
            parts = key.split(".")
            if len(parts) > k:
                longer += 1
                short.setdefault(".".join(parts[k:]), leaf)
        if len(short) == longer and all(r in short for r in refs):
            return short, k
    return rendered, 0


def ascend(refs, rendered):
    """The scheme's leaf references with each one the rendering has no passage of, nor passages under,
    replaced by the nearest rendered passage above it, once for a run of them: a scheme whose leaves are
    inline elements the reader does not render as passages (`seg` or `cit` inside a division: the PTA's
    sermons, First1K's Diogenes Laertius excerpts), so the division's passage faces the translation's
    division. A rendering of one unreferenced passage ("" from markup.leaves) takes every leaf. A leaf
    with no rendered passage above it stays, for the dash. Returns (references, those folded up)."""
    out, folded = [], []
    for r in refs:
        if r in rendered:
            out.append(r)
            continue
        parts = r.split(".")
        up = next((".".join(parts[:i]) for i in range(len(parts) - 1, -1, -1) if ".".join(parts[:i]) in rendered), None)
        if up is None:
            out.append(r)
            continue
        folded.append(r)
        if not out or out[-1] != up:
            out.append(up)
    return out, folded


def deepest(refs):
    """The number of parts of the deepest reference; 0 for none."""
    return max((len(r.split(".")) for r in refs), default=0)


def extend_refs(refs, rendered, depth, tops):
    """The scheme's leaf references `refs` with the rendered passages (markup.leaves, document
    order) the scheme does not cite: those of at most `depth` parts whose top division is among
    `tops` (the scheme's first level). Returns (references in document order, those added); the
    scheme's alone when the rendering lacks any of them."""
    known = set(refs)
    if any(r not in rendered for r in refs):
        return list(refs), []
    tops = set(tops)
    extra = {r for r in rendered if r not in known and len(r.split(".")) <= depth and r.split(".")[0] in tops}
    if not extra:
        return list(refs), []
    order = [r for r in rendered if r in known or r in extra]
    return order, [r for r in order if r in extra]


def fold_shallow(units, depth):
    """A unit of fewer than `depth` parts present on one side only (a poem-level passage: the
    scheme reaches no deeper there) takes the units under its reference that follow it and lack
    that side into its own, their leaves on the other side in order, numbered as the range.
    Returns (units, number folded)."""
    out, folded, open_unit, side = [], 0, None, None
    for u in units:
        if open_unit is not None and u.ref.startswith(open_unit.path[0] + ".") and not getattr(u, side) and getattr(u, other(side)):
            setattr(open_unit, other(side), getattr(open_unit, other(side)) + getattr(u, other(side)))
            open_unit.ref = u.ref if not open_unit.folded else f"{open_unit.ref.split('–')[0]}–{u.ref}"
            open_unit.folded = True
            folded += 1
            continue
        out.append(u)
        shallow = len(u.ref.split(".")) < depth and bool(u.left) != bool(u.right)
        open_unit, side = (u, "left" if u.left else "right") if shallow else (None, None)
    return out, folded


def under(ref, divisions):
    """A reference (or the first of a range) lies in one of `divisions` or is one of them."""
    first = str(ref or "").split("-")[0]
    return any(first == d or first.startswith(d + ".") for d in divisions)


def drop_under(units, divisions):
    """The units outside `divisions` (the edition's back matter, markup.back_matter_refs), and the
    references of those left out."""
    kept, gone = [], []
    for u in units:
        (gone if under(u.ref, divisions) else kept).append(u)
    return kept, [u.ref for u in gone]


def other(side):
    return "right" if side == "left" else "left"


def fold_covered(units, covers, depth):
    """`covers`: right leaf reference -> the left references its passage covers. A unit with no
    right side whose reference a preceding right-hand passage covers joins that passage's unit:
    its left leaves follow, and the unit's reference becomes the range (`35–37`). The passage's
    own unit and the covered ones must follow each other with nothing uncovered between; a unit
    no passage covers stays as it is. Returns (units, number folded)."""
    key = lambda ref: ".".join(ref.split(".")[:depth])
    out, folded, open_unit, pending = [], 0, None, set()
    for u in units:
        if not u.right and open_unit is not None and u.ref in pending and not (depth > 1 and u.book_start):   # a single level: every unit 'opens a book'
            open_unit.left = open_unit.left + u.left
            open_unit.ref = f"{open_unit.ref.split('–')[0]}–{u.ref}"
            open_unit.folded = True
            folded += 1
            continue
        out.append(u)
        if u.right:
            open_unit = u
            pending = {key(c) for r in u.right for c in covers.get(r, [])} - {u.ref}
        else:
            open_unit, pending = None, set()           # an uncovered gap ends the run
    return out, folded
