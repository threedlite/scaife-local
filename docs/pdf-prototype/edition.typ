// Facing-page bilingual edition (PDF-EXPORT-PLAN.md §4): source on every verso, translation on the
// facing recto, the same passages on both pages of a spread. Input: passages.json beside this file.
#let data = json("passages.json")
#let meta = data.meta
#let page-w = 148mm
#let page-h = 210mm
#let m = (inside: 16mm, outside: 20mm, top: 20mm, bottom: 18mm)
#let body-w = page-w - m.inside - m.outside
#let body-h = page-h - m.top - m.bottom
#let fill = 0.985            // packing uses this share of the text block height
#let gap = 7pt               // between passages
#let move-whole = 0.40       // a passage shorter than this share of a page moves whole to the next spread
#let latin-font = ("Gentium Plus",)
#let arabic-font = ("Amiri",)
#let grey = luma(45%)

#set document(title: meta.author + ", " + meta.title, author: meta.author)
#set page(width: page-w, height: page-h, margin: (inside: m.inside, outside: m.outside, top: m.top, bottom: m.bottom), numbering: none)
#set text(font: latin-font, size: 10.5pt, lang: "en")
#set par(justify: true, leading: 0.5em, spacing: 0.5em)
#set heading(numbering: none)
#show heading.where(level: 1): it => block(above: 0pt, below: 0pt, text(size: 13pt, weight: "regular", it.body))

// ---------- text of one side ----------
#let side-text(side, body) = {
  if side == "src" {
    if meta.src_lang == "ara" { text(font: arabic-font, size: 12.5pt, lang: "ar", dir: rtl, hyphenate: false, body) }
    else if meta.src_lang == "lat" { text(lang: "la", hyphenate: true, body) }
    else { text(lang: "el", hyphenate: false, body) }   // Ancient Greek: no hyphenation patterns; lang only for shaping
  } else { text(lang: "en", hyphenate: true, body) }
}
#let words(toks) = toks.join(" ")

// A passage (or the rest of one) as a block of the text-block width, its number in the outer margin.
#let passage(side, ref, toks, numbered: true) = block(width: 100%, above: 0pt, below: 0pt, {
  if numbered {
    let num = text(size: 7.5pt, fill: grey, ref)
    if side == "src" { place(top + left, dx: -m.outside, box(width: m.outside - 3mm, align(right, num))) }
    else { place(top + right, dx: m.outside, box(width: m.outside - 3mm, align(left, num))) }
  }
  side-text(side, words(toks))
})

// ---------- running head and page number ----------
#let head(side, first, last) = context {
  let n = counter(page).get().first()
  let label = if side == "src" { smallcaps(upper(meta.author) + " · " + upper(meta.title)) } else { smallcaps(upper(meta.labels.at(0) + " " + first.split(".").at(0)) + " · " + first + "–" + last) }
  set text(size: 8.5pt, fill: grey)
  grid(columns: (1fr, auto, 1fr), align: (left, center, right),
    if calc.even(n) [#n] else [], label, if calc.odd(n) [#n] else [])
}
#let text-page(side, items, first, last) = page(header: head(side, first, last), items)

// ---------- front matter ----------
#let front = {
  page(header: none, {
    v(1fr)
    align(center, {
      text(size: 14pt, smallcaps(upper(meta.author))); v(1.2em)
      text(size: 20pt, meta.title); v(2.5em)
      text(size: 10.5pt, upper(if meta.src_lang == "grc" [Greek text] else if meta.src_lang == "lat" [Latin text] else if meta.src_lang == "ara" [Arabic text] else [Source text])); v(0.4em)
      text(size: 9pt, fill: grey, meta.src_urn); v(1.6em)
      text(size: 10.5pt, upper[English translation]); v(0.4em)
      text(size: 9pt, meta.translator); v(0.4em)
      text(size: 9pt, fill: grey, meta.tgt_urn)
    })
    v(1.5fr)
  })
  page(header: none, {   // imprint, verso
    v(1fr)
    set text(size: 8.5pt)
    [Source edition: #meta.src_urn. #meta.src_licence \ \ Translation: #meta.tgt_urn. #meta.tgt_licence \ \ Generated from the local Scaife Viewer on #meta.generated. The page facing each left-hand page carries the same passages in translation.]
  })
  if meta.quality != "" {
    page(header: none, {
      heading(level: 2, outlined: false, text(size: 13pt)[About this translation])
      set text(size: 9.5pt)
      par(meta.quality)
      v(1em)
      par(meta.project)
    })
  }
  page(header: none, outline(title: text(size: 13pt)[Contents], depth: 1))
}

// ---------- spreads ----------
#front
#pagebreak(to: "even", weak: true)
#context {
  let H(side, toks) = measure(block(width: body-w, side-text(side, words(toks)))).height
  let cap = body-h * fill
  // largest k such that the first k words fit in `room`; 0 if not even one line fits
  let prefix(side, toks, room) = {
    let lo = 0; let hi = toks.len()
    while lo < hi {
      let mid = calc.ceil((lo + hi) / 2)
      if H(side, toks.slice(0, mid)) <= room { lo = mid } else { hi = mid - 1 }
    }
    lo
  }
  let empty = (src: (), tgt: (), hs: 0pt, ht: 0pt, refs: ())
  // state is passed and returned: Typst closures cannot assign to outer variables
  let add(cur, side, item, h) = {
    if side == "src" { cur.src.push(item); cur.hs += h + (if cur.src.len() > 1 { gap } else { 0pt }) }
    else { cur.tgt.push(item); cur.ht += h + (if cur.tgt.len() > 1 { gap } else { 0pt }) }
    cur
  }
  let room(cur, side) = cap - (if side == "src" { cur.hs + (if cur.src.len() > 0 { gap } else { 0pt }) } else { cur.ht + (if cur.tgt.len() > 0 { gap } else { 0pt }) })
  let spreads = ()
  let cur = empty
  for u in data.units {
    if u.book_start and cur.refs.len() > 0 { spreads.push(cur); cur = empty }
    let s = u.src; let t = u.tgt; let numbered = true
    if u.book_start {
      let hd = heading(level: 1, upper(meta.labels.at(0).first()) + meta.labels.at(0).slice(1) + " " + u.path.at(0))
      let hh = measure(block(width: body-w, hd)).height
      cur = add(cur, "src", hd, hh)
      cur = add(cur, "tgt", block(above: 0pt, below: 0pt, text(size: 13pt, upper(meta.labels.at(0).first()) + meta.labels.at(0).slice(1) + " " + u.path.at(0))), hh)
    }
    let hs = H("src", s); let ht = H("tgt", t)
    if hs <= room(cur, "src") and ht <= room(cur, "tgt") {
      cur = add(cur, "src", passage("src", u.ref, s), hs); cur = add(cur, "tgt", passage("tgt", u.ref, t), ht); cur.refs.push(u.ref)
    } else if hs < cap * move-whole and ht < cap * move-whole {
      if cur.refs.len() > 0 { spreads.push(cur); cur = empty }
      cur = add(cur, "src", passage("src", u.ref, s), hs); cur = add(cur, "tgt", passage("tgt", u.ref, t), ht); cur.refs.push(u.ref)
    } else {
      // split: fill both pages, carry the remainders to the next spread until the passage is placed
      while s.len() > 0 or t.len() > 0 {
        let ks = if s.len() > 0 { prefix("src", s, room(cur, "src")) } else { 0 }
        let kt = if t.len() > 0 { prefix("tgt", t, room(cur, "tgt")) } else { 0 }
        if ks > 0 { cur = add(cur, "src", passage("src", u.ref, s.slice(0, ks), numbered: numbered), H("src", s.slice(0, ks))) }
        if kt > 0 { cur = add(cur, "tgt", passage("tgt", u.ref, t.slice(0, kt), numbered: numbered), H("tgt", t.slice(0, kt))) }
        if numbered or cur.refs.len() == 0 { cur.refs.push(u.ref) }
        s = s.slice(ks); t = t.slice(kt); numbered = false
        if s.len() > 0 or t.len() > 0 { spreads.push(cur); cur = empty }
      }
    }
  }
  if cur.refs.len() > 0 { spreads.push(cur) }
  let out = ()
  for sp in spreads {
    let first = sp.refs.first(); let last = sp.refs.last()
    out.push(text-page("src", sp.src.join(v(gap)), first, last))
    out.push(text-page("tgt", sp.tgt.join(v(gap)), first, last))
  }
  out.join()
}
