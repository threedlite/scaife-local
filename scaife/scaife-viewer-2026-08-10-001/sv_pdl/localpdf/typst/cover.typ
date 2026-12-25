// A plain paperback cover for print on demand (printrules.py for the figures): one page holding the
// back cover, the spine and the front cover with bleed all round, white, black type, no image. The
// document reads cover.json beside it (build.py writes it: trim, page count, the names). Nothing is
// set nearer the trim than the safe zone; the back cover's lower right corner, where the printer
// puts the barcode, stays white; spine text appears only when the page count allows it and the text
// fits the spine at its one size (type sizes never change to make something fit).
#let c = json("cover.json")
#let inch = 1in
#let trim-w = c.trim_w * inch
#let trim-h = c.trim_h * inch
#let bleed = c.bleed * inch
#let safe = c.safe * inch
#let spine = c.spine * inch
#let clear = c.spine_clear * inch
#let bar-w = c.barcode_w * inch
#let bar-h = c.barcode_h * inch
#let page-w = 2 * trim-w + spine + 2 * bleed
#let page-h = trim-h + 2 * bleed
#let grey = luma(45%)
#set document(title: c.author + ", " + c.title + " (cover)", author: c.author)
#set page(width: page-w, height: page-h, margin: 0pt, fill: white)
#set text(font: ("Gentium Plus",), size: 10.5pt, lang: "en")
#set par(justify: false)

// back cover: from the left bleed edge to the spine
#let back-x = bleed + safe
#let back-w = trim-w - 2 * safe
#place(top + left, dx: back-x, dy: bleed + safe, block(width: back-w, height: trim-h - 2 * safe - bar-h - safe, {
  text(size: 14pt, smallcaps(upper(c.author))); v(0.6em)
  text(size: 13pt, c.title); v(1.2em)
  set text(size: 9.5pt)
  for p in c.back { par(p); v(0.6em) }
}))
// the barcode box (lower right of the back cover) is left white: nothing is placed in it

// spine: text along the spine, reading top to bottom, only when the printer allows it and it fits
#let spine-x = bleed + trim-w
#if c.spine_text != "" {
  context {
    let line = text(size: 7.5pt, top-edge: "ascender", bottom-edge: "descender", c.spine_text)   // the whole line box, descenders included
    let m = measure(line)
    if m.height <= spine - 2 * clear and m.width <= trim-h - 2 * safe {
      place(top + left, dx: spine-x + (spine - m.height) / 2, dy: bleed + safe,
            rotate(90deg, origin: top + left, reflow: true, box(width: trim-h - 2 * safe, align(center, line))))
    }
  }
}

// front cover: from the spine to the right bleed edge
#let front-x = spine-x + spine + safe
#place(top + left, dx: front-x, dy: bleed + safe, block(width: trim-w - 2 * safe, height: trim-h - 2 * safe, {
  v(1fr)
  align(center, {
    text(size: 14pt, smallcaps(upper(c.author))); v(1.2em)
    text(size: 20pt, c.title); v(2em)
    if c.volume != "" { text(size: 13pt, c.volume); v(1.5em) }   // a volume of a set: the range of divisions it holds
    text(size: 10.5pt, c.subtitle)
    if c.translator != "" { v(2em); text(size: 9pt, fill: grey, c.translator) }
  })
  v(1.5fr)
}))
