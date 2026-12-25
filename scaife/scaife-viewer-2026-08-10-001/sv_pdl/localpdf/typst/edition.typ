// Facing-page bilingual edition (PDF-EXPORT-PLAN.md §4): the source on every verso, the
// translation on the facing recto, the same passages on both pages of a spread. The
// document reads passages.json beside it (sv_pdl/localpdf/document.py writes it) and
// decides every page break itself by measuring each passage on each side. The page is a
// print-on-demand trim size (5.5 × 8.5 in, KDP's US size nearest A5; "a5" for the old size);
// the inside margin is what build.py found the page count to require (meta.gutter_mm, from
// printrules.gutter_mm; 16 mm when the data says nothing), a short book ends with the blank
// pages meta.pad_pages, and a volume of a long book says so on its title page (meta.volume).
#let data = json("passages.json")
#let meta = data.meta
#let half-letter = meta.page == "half-letter"
#let page-w = if half-letter { 5.5in } else { 148mm }
#let page-h = if half-letter { 8.5in } else { 210mm }
// the margins in millimetres come from printrules.margins_mm (build.py writes them as meta.margins): inside and
// outside are equal (the text block is centred; the user's rule), each the larger of the gutter the page count
// needs and the safe edge plus the passage number's column and its gap (the column is in the outer margin);
// the top holds the running head wholly outside the safe edge; nothing is set nearer the trim than `edge`
// (printrules.MARGIN_MIN_IN, half an inch: the least margin the print-on-demand services accept, on every side)
#let mm = meta.at("margins", default: (inside: meta.at("gutter_mm", default: 20.7), outside: 20.7, top: 22.7, bottom: 18, edge: 12.7, num_gap: 2, head_ascent: 5))   // data without margins (tests): the gutter it names
#let m = (inside: mm.inside * 1mm, outside: mm.outside * 1mm, top: mm.top * 1mm, bottom: mm.bottom * 1mm)
#let volume = meta.at("volume", default: none)
#let edge = mm.edge * 1mm    // the safe edge: no ink nearer the trim than this, the running head and the passage numbers included
#let num-w = m.outside - edge - mm.num_gap * 1mm   // the passage number's column: from the safe edge to the gap before the text
#let body-w = page-w - m.inside - m.outside
#let body-h = page-h - m.top - m.bottom
#let fill = 0.985            // the share of the text block a spread may use (measure and layout agree; this is the rounding margin)
#let gap = 7pt               // between passages
#let move-whole = 0.40       // a passage shorter than this share of a page moves whole to the next spread instead of splitting
#let step = 512              // words: the first prefix of a passage measured when it is fitted to a page (a page of this trim holds about 350)
#let latin-font = ("Gentium Plus",)
#let arabic-font = ("Amiri",)
#let grey = luma(45%)
#let child-mark = "\u{E000}"  // markup.CHILD_MARK: the token is a leaf number set inline on the deeper side
#let note-mark = "\u{E001}"   // markup.NOTE_MARK: "mark k mark" inside a token is the passage's note k at that point (document.footnotes)
#let line-mark = "\u{E002}"   // markup.LINE_MARK: a line break here (a speaker label on its own line, a TEI lb)
#let none-mark = "\u{E003}"   // markup.NONE_MARK: the side has this passage but no words to set (nothing owed): nothing, not the dash of a missing passage
#let books = meta.labels.len() > 1   // top-level divisions exist: fresh spreads, headings, a contents page
#let cap-first(s) = if s.len() == 0 { s } else { upper(s.first()) + s.slice(1) }
#let division(u) = cap-first(meta.labels.at(0)) + " " + u.path.at(0)
#let lang-title(lang, name) = upper(name + " text")

#set document(title: meta.author + ", " + meta.title + " (" + meta.src_label + (if meta.bilingual { " with " + meta.tgt_label } else { "" }) + ")", author: meta.author)
#set page(width: page-w, height: page-h, margin: (inside: m.inside, outside: m.outside, top: m.top, bottom: m.bottom), header-ascent: mm.head_ascent * 1mm, numbering: none)   // the running head sits head_ascent above the text block, its top still under the safe edge
#set text(font: latin-font, size: 10.5pt, lang: "en", overhang: false)   // no punctuation hangs past the text's edge into the margins (the printer's gutter is measured to the ink)
#set par(justify: true, leading: 0.5em, spacing: 0.5em)
#set heading(numbering: none)
#show heading.where(level: 1): it => block(above: 0pt, below: 0pt, text(size: 13pt, weight: "regular", it.body))
#show outline.entry: it => text(size: 10.5pt, it)

// ---------- the text of one side ----------
#let side-text(side, body) = {
  let lang = if side == "src" { meta.src_lang } else { meta.tgt_lang }
  if lang == "ara" { text(font: arabic-font, size: 12.5pt, lang: "ar", dir: rtl, hyphenate: false, body) }
  else if lang == "lat" { text(lang: "la", hyphenate: true, body) }
  else if lang == "grc" { text(lang: "el", hyphenate: false, body) }   // no polytonic hyphenation patterns exist; lang only for shaping
  else if lang == "eng" or lang == "" { text(lang: "en", hyphenate: true, body) }
  else { text(hyphenate: false, body) }
}
#let piece(w) = if w.starts-with(child-mark) { h(0pt) + super(text(size: 7pt, fill: grey, w.trim(child-mark, at: start))) } else { w }
// the indices of the notes marked in these tokens, in order
#let note-idx(toks) = {
  let out = ()
  for t in toks { let ps = t.split(note-mark); let i = 1; while i < ps.len() { out.push(int(ps.at(i))); i += 2 } }
  out
}
// The words, a note's mark set as a superscript number counted on from `note-base` (the packed
// spreads: the page's footnotes) or, given `foot` (the notes' contents), as Typst's own footnote.
#let words(toks, note-base: 1, foot: none) = {
  let n = note-base - 1
  let out = []
  let line-start = true     // no space opens a line: not at the start, not after a break
  for t in toks {
    if t == line-mark { out += linebreak(); line-start = true; continue }
    if t == none-mark { continue }
    let ps = t.split(note-mark)
    let body = piece(ps.at(0))
    let i = 1
    while i < ps.len() {
      n += 1
      body += if foot == none { h(0pt) + super(text(size: 7pt, str(n))) } else { footnote(foot.at(int(ps.at(i)))) }
      if i + 1 < ps.len() { body += ps.at(i + 1) }
      i += 2
    }
    if not line-start { out += " " }
    out += body
    line-start = false
  }
  out
}

// The passage number for its margin column (`num-w` wide): a long reference (a range "7.52–7.157",
// a named part "propositiones.1") may break after its dots and dashes, and a part wider than the
// column breaks anywhere, so no number ever runs into the safe edge. The type size
// never changes (the user's rule for all text): 7.5 pt, on one line in the plain case.
#let margin-num(ref) = context {
  let zws = "\u{200B}"
  let shown = ref.replace(".", "." + zws).replace("–", "–" + zws)
  let widest = calc.max(0pt, ..shown.split(zws).map(p => measure(text(size: 7.5pt, p)).width))   // a part with its dot or dash
  if widest > num-w { shown = shown.clusters().join(zws) }
  par(justify: false, leading: 0.25em, spacing: 0pt, text(size: 7.5pt, fill: grey, shown))
}
// A passage, or the rest of one, as a block of the text-block width, its number in the outer margin.
// Measuring and placing use this same function, so the two heights agree.
#let passage(side, ref, toks, heads: (), numbered: true, note-base: 1, foot: none) = block(width: 100%, above: 0pt, below: 0pt, {
  if numbered {
    if side == "src" { place(top + left, dx: -m.outside + edge, box(width: num-w, align(right, margin-num(ref)))) }
    else { place(top + right, dx: m.outside - edge, box(width: num-w, align(left, margin-num(ref)))) }
  }
  for hd in heads { align(center, side-text(side, text(size: 11pt, hd))); v(0.4em) }
  if toks.len() == 0 { text(fill: grey, "—") } else { side-text(side, words(toks, note-base: note-base, foot: foot)) }
})
// The footnotes at the foot of a page: (n, ref, text) each, numbered afresh on every page.
#let notes-block(side, notes) = block(width: 100%, above: 0pt, below: 0pt, {
  set text(size: 8pt)
  set par(justify: false, leading: 0.4em, spacing: 0.3em)
  line(length: 25%, stroke: 0.4pt + grey)
  v(0.3em)
  for nt in notes { par(super(str(nt.n)) + sym.space.nobreak + text(fill: grey, nt.ref) + " " + side-text(side, nt.text)) }
})
#let division-head(side, u) = block(width: 100%, above: 0pt, below: 0pt, {
  if side == "src" { heading(level: 1, division(u)) } else { text(size: 13pt, division(u)) }
  v(0.8em)
})

// ---------- running head and page number ----------
// One line, always: the head sits in the top margin above the text block (page.header-ascent), and a second
// line would rise into the safe edge. The page number has a fixed column at each side; the label takes the
// rest, and when it is wider than that it is shortened by rule, never set smaller: the verso drops the author
// (the title names the book; the cover has both), the recto drops the division before the reference range,
// then the range's end; when not even the shortest form fits, the label is left out and the number stays.
#let num-col = 26pt          // three ems of the head's 8.5 pt type, as an absolute length (the measure below compares lengths)
#let head(side, first, last) = context {
  let n = counter(page).get().first()
  let candidates = if side == "src" or not meta.bilingual { (upper(meta.author) + " · " + upper(meta.title), upper(meta.title), upper(meta.author)) }
    else {
      let range = first + (if last != first { "–" + last } else { "" })
      if books { (upper(meta.labels.at(0) + " " + first.split(".").at(0)) + " · " + range, range, first) } else { (range, first) }
    }
  set text(size: 8.5pt, fill: grey)
  let room = body-w - 2 * num-col - 9pt
  let shown = candidates.find(c => measure(smallcaps(c)).width <= room)
  let label = if shown == none { [] } else { smallcaps(shown) }   // nothing fits on one line (a lexicon's entry names as division ids): the head is only the page number, never a second line
  grid(columns: (num-col, 1fr, num-col), align: (left, center, right),
    if calc.even(n) [#n] else [], label, if calc.odd(n) [#n] else [])
}
#let text-page(side, items, first, last, notes) = page(header: head(side, first, last), { items; if notes.len() > 0 { v(1fr); notes-block(side, notes) } })
#let front-page(body) = page(header: context { set text(size: 8.5pt, fill: grey); let n = counter(page).get().first(); if calc.even(n) [#n] else { align(right)[#n] } }, body)

// ---------- front matter: title page (page 1, a recto), imprint, about, contents ----------
#front-page({
  set par(justify: false)
  v(1fr)
  align(center, {
    text(size: 14pt, smallcaps(upper(meta.author))); v(1.2em)
    text(size: 20pt, meta.title); v(0.8em)
    if meta.at("orig_title", default: "") != "" { text(size: 10.5pt, fill: grey, meta.orig_title); v(0.3em) }   // the catalogue's title under the English one
    v(1.7em)
    if volume != none { text(size: 10.5pt, "Volume " + str(volume.n) + " of " + str(volume.of)); v(0.4em); text(size: 9pt, volume.label); v(2em) }
    text(size: 10.5pt, lang-title(meta.src_lang, meta.src_lang_name)); v(0.4em)
    if meta.src_source != "" { text(size: 9pt, meta.src_source); v(0.3em) }
    text(size: 8pt, fill: grey, meta.src_urn)
    if meta.bilingual {
      v(1.6em)
      text(size: 10.5pt, upper(meta.tgt_lang_name + " translation")); v(0.4em)
      if meta.translator != "" { text(size: 9pt, meta.translator); v(0.3em) }
      text(size: 8pt, fill: grey, meta.tgt_urn)
    }
  })
  v(1.5fr)
})
#front-page({
  v(1fr)
  set text(size: 8.5pt)
  set par(justify: false)
  [#lang-title(meta.src_lang, meta.src_lang_name): #meta.src_urn.#if meta.src_source != "" [ #meta.src_source.]#if meta.src_licence != "" [ #meta.src_licence.]]
  if meta.bilingual {
    v(0.8em)
    [#upper(meta.tgt_lang_name + " translation"): #meta.tgt_urn.#if meta.translator != "" [ #meta.translator.]#if meta.tgt_licence != "" [ #meta.tgt_licence.]]
  }
  v(0.8em)
  [Generated from the local Scaife Viewer on #meta.generated.#if meta.bilingual [ Each left-hand page carries the source, the facing right-hand page the same passages in translation; a passage too long for the space left on a spread continues at the top of the next.]]
})
#if meta.quality != "" {
  front-page({
    text(size: 13pt)[About this translation]
    v(1em)
    set text(size: 9.5pt)
    par(meta.quality)
    if meta.project != "" { v(1em); par(meta.project) }
  })
}
#if books { front-page(outline(title: text(size: 13pt)[Contents], depth: 1)) }

// ---------- the text: packed spreads (bilingual) or a plain flow ----------
#pagebreak(to: "even", weak: true)
#if not meta.bilingual {
  set page(header: head("src", "", ""))
  for u in data.units {
    if books and u.book_start { pagebreak(weak: true); division-head("src", u); v(gap) }
    passage("src", u.ref, u.src, heads: u.heads_src, foot: u.at("notes_src", default: ()).map(x => side-text("src", text(size: 8pt, x)))); v(gap)
  }
} else {
  context {
    let H(side, ref, toks, heads: (), numbered: true, note-base: 1) = measure(block(width: body-w, passage(side, ref, toks, heads: heads, numbered: numbered, note-base: note-base))).height
    let NH(side, notes) = if notes.len() == 0 { 0pt } else { measure(block(width: body-w, notes-block(side, notes))).height + gap }
    let cap = body-h * fill
    // state is passed and returned: Typst closures cannot assign to outer variables
    let empty = (src: (), tgt: (), hs: 0pt, ht: 0pt, refs: (), ns: (), nt: ())
    let side-notes(cur, side) = if side == "src" { cur.ns } else { cur.nt }
    // the page's footnotes once these tokens are placed: their notes numbered on from the page's
    let notes-after(cur, side, ref, toks, all) = {
      let lst = side-notes(cur, side)
      for i in note-idx(toks) { lst.push((n: lst.len() + 1, ref: ref, text: all.at(i))) }
      lst
    }
    // the height a passage, or part of one, needs on the page: its block and what its notes add at the foot
    let need(cur, side, ref, toks, heads, numbered, all) = H(side, ref, toks, heads: heads, numbered: numbered, note-base: side-notes(cur, side).len() + 1) + NH(side, notes-after(cur, side, ref, toks, all)) - NH(side, side-notes(cur, side))
    let room(cur, side) = cap - (if side == "src" { cur.hs + (if cur.src.len() > 0 { gap } else { 0pt }) } else { cur.ht + (if cur.tgt.len() > 0 { gap } else { 0pt }) }) - NH(side, side-notes(cur, side))
    let add(cur, side, item, h) = {
      if side == "src" { cur.src.push(item); cur.hs += h + (if cur.src.len() > 1 { gap } else { 0pt }) }
      else { cur.tgt.push(item); cur.ht += h + (if cur.tgt.len() > 1 { gap } else { 0pt }) }
      cur
    }
    let place(cur, side, ref, toks, heads, numbered, all) = {
      let base = side-notes(cur, side).len() + 1
      cur = add(cur, side, passage(side, ref, toks, heads: heads, numbered: numbered, note-base: base), H(side, ref, toks, heads: heads, numbered: numbered, note-base: base))
      let lst = notes-after(cur, side, ref, toks, all)
      if side == "src" { cur.ns = lst } else { cur.nt = lst }
      cur
    }
    // Largest k such that the first k words, with their notes, fit in `room`; 0 if not even one line fits.
    // Measured on prefixes grown from `step` words by doubling, then narrowed between the last two:
    // a passage of a hundred pages is measured a page or two at a time, never whole for every spread
    // (the cost of measuring a paragraph grows faster than its length; the whole of a long passage
    // measured once per spread made a book of one division take hours, and a cap on the spreads cut it short).
    let prefix(cur, side, ref, toks, heads, numbered, all, room) = {
      let n = toks.len()
      let lo = 0
      let hi = calc.min(n, step)
      while need(cur, side, ref, toks.slice(0, hi), heads, numbered, all) <= room {
        if hi == n { return n }
        lo = hi
        hi = calc.min(n, hi * 2)
      }
      while hi - lo > 1 {
        let mid = calc.floor((lo + hi) / 2)
        if need(cur, side, ref, toks.slice(0, mid), heads, numbered, all) <= room { lo = mid } else { hi = mid }
      }
      lo
    }
    // the characters of a run of tokens, and the fewest of the first `cap` tokens whose characters reach `target` (at least one)
    let chars(toks) = toks.fold(0, (a, w) => a + w.len())
    let take-chars(toks, cap, target) = { let n = 0; let c = 0; while n < cap and c < target { c += toks.at(n).len(); n += 1 }; calc.max(1, n) }
    let spreads = ()
    let cur = empty
    for u in data.units {
      let opens = books and u.book_start
      if opens and cur.refs.len() > 0 { spreads.push(cur); cur = empty }
      if opens {
        let hh = measure(block(width: body-w, division-head("src", u))).height
        cur = add(cur, "src", division-head("src", u), hh)
        cur = add(cur, "tgt", division-head("tgt", u), hh)
      }
      let s = u.src; let t = u.tgt; let hs-heads = u.heads_src; let ht-heads = u.heads_tgt
      let ns = u.at("notes_src", default: ()); let nt = u.at("notes_tgt", default: ())
      let ks = prefix(cur, "src", u.ref, s, hs-heads, true, ns, room(cur, "src")); let kt = prefix(cur, "tgt", u.ref, t, ht-heads, true, nt, room(cur, "tgt"))
      if ks == s.len() and kt == t.len() {
        cur = place(cur, "src", u.ref, s, hs-heads, true, ns); cur = place(cur, "tgt", u.ref, t, ht-heads, true, nt); cur.refs.push(u.ref)
      } else if prefix(cur, "src", u.ref, s, hs-heads, true, ns, cap * move-whole) == s.len() and prefix(cur, "tgt", u.ref, t, ht-heads, true, nt, cap * move-whole) == t.len() {
        if cur.refs.len() > 0 { spreads.push(cur); cur = empty }
        cur = place(cur, "src", u.ref, s, hs-heads, true, ns); cur = place(cur, "tgt", u.ref, t, ht-heads, true, nt); cur.refs.push(u.ref)
      } else {
        // split: fill both pages (the shorter side paced, below), carry the remainders to the next spread until the passage is placed; each
        // side keeps its number and heads until its first words are set, and a word no page can hold is set anyway
        let numbered-s = true; let numbered-t = true
        let cs = chars(s); let ct = chars(t)          // characters left on each side, for the pacing
        while s.len() > 0 or t.len() > 0 or numbered-s or numbered-t {
          let ks = if s.len() > 0 { prefix(cur, "src", u.ref, s, hs-heads, numbered-s, ns, room(cur, "src")) } else { 0 }
          let kt = if t.len() > 0 { prefix(cur, "tgt", u.ref, t, ht-heads, numbered-t, nt, room(cur, "tgt")) } else { 0 }
          // pacing: while both sides have words left, the side that would end first at full pages takes only its
          // share of this spread (its remainder in the proportion the other side's page is of that side's
          // remainder), so the two sides of a passage end on the same spread; without it the shorter side ended
          // pages early and every page of the longer side's rest faced a blank one (a commentary's chapter of
          // fifty thousand words). Shares are reckoned in characters, not words: a tail of longer words (an
          // editor's German after the Greek) takes more pages than its word count says, and words alone let
          // the other side run out 18 pages early. A side whose page is already full (nothing fits) holds the
          // other side too, so neither runs ahead on a spread the other cannot use. The paced page ends in
          // white space; the type size never changes.
          if s.len() > 0 and t.len() > 0 {
            if ks == 0 or kt == 0 { ks = 0; kt = 0 }
            else {
              let cks = chars(s.slice(0, ks)); let ckt = chars(t.slice(0, kt))
              if cs * ckt < ct * cks { ks = take-chars(s, ks, cs * ckt / ct) }        // the source ends first (fewer spreads left): its share
              else if ct * cks < cs * ckt { kt = take-chars(t, kt, ct * cks / cs) }   // the translation ends first: its share
            }
          }
          let did-s = ks > 0 or (numbered-s and s.len() == 0)
          let did-t = kt > 0 or (numbered-t and t.len() == 0)
          if not did-s and not did-t and cur.src.len() == 0 and cur.tgt.len() == 0 {
            ks = calc.min(1, s.len()); kt = calc.min(1, t.len()); did-s = ks > 0; did-t = kt > 0
          }
          if did-s { cur = place(cur, "src", u.ref, s.slice(0, ks), hs-heads, numbered-s, ns); numbered-s = false; hs-heads = () }
          if did-t { cur = place(cur, "tgt", u.ref, t.slice(0, kt), ht-heads, numbered-t, nt); numbered-t = false; ht-heads = () }
          if cur.refs.len() == 0 or cur.refs.last() != u.ref { cur.refs.push(u.ref) }
          cs -= chars(s.slice(0, ks)); ct -= chars(t.slice(0, kt))
          s = s.slice(ks); t = t.slice(kt)
          if s.len() > 0 or t.len() > 0 { spreads.push(cur); cur = empty }
        }
      }
    }
    if cur.refs.len() > 0 { spreads.push(cur) }
    let out = ()
    for sp in spreads {
      let first = sp.refs.first(); let last = sp.refs.last()
      out.push(pagebreak(to: "even", weak: true))   // the source page is always a verso: a page that overflowed (a heading taller than a page) never shifts the pairing of the rest of the book
      out.push(text-page("src", sp.src.join(v(gap)), first, last, sp.ns))
      out.push(text-page("tgt", sp.tgt.join(v(gap)), first, last, sp.nt))
    }
    out.join()
  }
}

// ---------- pages at the end: a short book brought to the printer's minimum (build.py), each saying it is left blank ----------
#for _ in range(meta.at("pad_pages", default: 0)) { page(header: none, align(center + horizon, text(size: 8.5pt, fill: grey, meta.at("pad_text", default: "This page intentionally left blank.")))) }
