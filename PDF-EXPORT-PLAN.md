# Plan: bilingual PDF export from the local Scaife Viewer

A Loeb-style edition as a PDF: the source text (Greek, Latin or Arabic) on the left-hand
page, the translation facing it on the right, the same passages on both pages of every
spread. Status: **built and tested, uncommitted** (2026-12-02; `PDF-EXPORT-COMMIT.md` says
how to commit it, README "PDF export" how it works). Figures marked *verified* were
measured on this checkout and the running stack. What the build settled, beyond §8:

- Typst's measuring inside the layout holds at scale: one `measure` per passage per side
  plus a prefix search per split, and the measured height agrees with the laid-out one
  (the parity check found no spread out of step on any text; `fill` 0.985). Through the
  viewer: Chariton with the kit's high translation 3.5 s and 229 pages (1.6 s of it
  Typst), the Muqaddimah about 60 s and 1,475 pages (34 s Typst, 2.2 GB; the stylesheet
  over each 2.3 MB file is 8 s), a Diodorus volume with the kit's translation 27 s.
- The pair of a translation with one volume of a work Perseus splits over several
  edition files (Diodorus: `perseus-grc4`, `-grc5`, `-grc6`; the kit's one translation
  covers fourteen books) set 2,355 pages, most of them a dash for books the volume does
  not hold. Rule added (`align.units_and_dropped`): a top-level division only one
  edition contains is left out of the pair and counted in the report; inside a shared
  division a missing passage still shows the dash, unless nothing is owed for it (no word in the edition's own script, struck out
  whole by the editor, or without words): then the facing side is blank, and the report lists
  the passage under `unowed_right`, not `missing_right`.
- Theocritus with the kit's translation (2026-12-11) set 1,569 of the Greek's 2,717 lines: the
  edition's `div[@n]/l[@n]` pattern does not descend into `sp`/`lg`, so neither the resolver
  nor the kit cites 1,142 lines, and the book, pairing the resolver's leaves, left them out on
  both sides without a count. Rule added (`align.extend_refs`, `markup.remainder`,
  `align.fold_shallow`): the rendering's references extend the scheme's at the leaf depth, a
  division's own text outside its cited parts is a passage of its own, and a passage cited at
  the poem on one side faces the lines under it as one unit; the report counts both. An
  unnumbered line among numbered ones (Gregory's dramatic poem: "Αἲ αἴ" opening a speech) goes
  with the numbered line before it, or the first after it when it opens its group
  (`markup.unnumbered_after`, `unnumbered_before`), never into the remainder.
- The site-wide cache middleware (900 s) cached the waiting page and the status JSON;
  both views carry never-cache headers now. A `.building` marker whose writer's pid is
  gone (a container restart) is stale at once, not after the timeout.
- The translation's notes (the kit's uncertainty notes, `note[@type='kit-uncertain']`, 153 in
  Diodorus's high translation; a Perseus translator's notes) are footnotes at the foot of its page,
  numbered afresh on each page: the packer measures them with the passage and keeps the page's
  foot for them. A note over 1,000 characters, or what passes 2,500 in one passage, is left out
  (Perseus's English carries 845 such notes), and so are an edition's own notes, its apparatus,
  which the reader opens on click (Chariton's Greek has 28, the Suda 34,000); both are counted.
  A passage with no word outside its notes, facing a translation with words (at least a third as
  many as the notes hold: a translation is never much shorter than its text), is a text an encoder
  wrapped in note tags (First1K's *Parts of Animals* 4.12, the whole chapter, which the kit
  translated): its notes are set as its text (`notes_as_text`). Facing no words, such notes are
  apparatus of something not given as text (the Almagest's tables, page images with their
  collation in notes) and stay out.

## 0. Summary

- **What.** A `Download PDF` link in the reader's existing *Export Passage* widget (and
  a URL anyone can call) that returns a typeset PDF of a **whole work**: portrait pages,
  the source edition on every verso (left, even page), the chosen translation on every
  recto (right, odd page), each spread holding the same passages on both sides, the way
  a Loeb volume does. Whole works only (decided 2026-12-02); passage-level alignment,
  which the files fix exactly, and no finer (decided 2026-12-02).
- **How.** Built **on demand in the viewer**, nothing pregenerated (decided 2026-12-02):
  a new Django app `sv_pdl/localpdf` reads the two editions through the CTS resolver the
  reader uses, writes a Typst document in which the passages are data, and Typst packs
  the spreads by measuring every passage on both sides as it lays the pages out, then
  writes the PDF. The first request for a pair builds it (seconds for most works, a
  waiting page for the longest), and the file is then served from a disk cache that is
  invalidated when either edition's file changes and bounded in size.
- **Layout in one sentence.** A printed book: 5.5 × 8.5 in portrait (the print-on-demand trim size; A5 selectable), one text column, the title
  page as page 1 on the right and one arabic page sequence from there, running heads in
  small caps, page numbers at the outer top corner, passage numbers in the outer margin
  on both pages, a spread ending where either page is full, a passage too long for the
  room left split on both sides at that point and resumed at the top of the next spread
  (the side that would end first paced over the spreads the passage takes, its share reckoned in
  characters, so both sides end on the same spread and no page faces a blank one; a side whose
  page is full holds the other on that spread), white space at the foot of the shorter page,
  book starts on a fresh spread, front
  matter with a title page, an imprint page, a contents page and, for the kit's
  translations, an "About this translation" page carrying the TEI quality record
  verbatim; delivered as single pages for a print shop or as A4 sheets each carrying one
  spread for home duplex printing.
- **Storage.** Only what is asked for: a built work is 0.5 to 3 MB (fonts plus a few
  KB a page); all 974 served editions would come to about 0.6 GB, which is the cap the
  cache never needs to reach. The corpus clone itself is 337 MB.
- **Cost.** About one week: a one-day host prototype on three texts settles the
  typesetting questions (§8), then the app, the widget, the image change, tests and
  README. Worst reasonable case two weeks if Typst's measuring turns out unfit and the
  fallback (WeasyPrint with an estimate-and-verify loop, §3) is needed.

## 1. Verified facts: the texts

- Editions are TEI files under the mounted corpora; the translation and its source
  share the citation scheme. *Verified* on Chariton: `tlg0554.tlg001.perseus-grc1.xml`
  and `tlg0554.tlg001.kit-eng1-high.xml` both declare `book / chapter / section` in
  `refsDecl`, and the body of each is `div[book]/div[chapter]/div[section]/p`, so
  `1.1.3` names the same passage in both. The kit writes a translation unit for every
  source unit (its export is passage-for-passage), so the kit pairs align completely
  **at the passage level**, and the PDF aligns at that level and no finer (decided
  2026-12-02). Sentence rows were considered and measured: a length-based aligner inside
  each passage pairs 79 % of Chariton's and 94 % of Diodorus's sentences one to one in
  0.2 s, but the pairing is inferred, 2–6 % of pairs are low-confidence and a third of
  the Muqaddimah's passages cannot be split at all; an inferred pairing has no place in
  an edition whose other figures are measured, so the passage, which the files fix
  exactly, is the unit.
- Perseus's own translations do not always go as deep as the source. *Verified* on
  Caesar: `phi0448.phi001.perseus-lat2.xml` declares `book / chapter / section`,
  `phi0448.phi001.perseus-eng2.xml` only `book / chapter`. The alignment unit for that
  pair is therefore the chapter, with the Latin's section numbers shown inline.
- Arabic: `kit-texts/data/ibnkhaldun/muqaddimah/ibnkhaldun.muqaddimah.kit-ara1.xml`
  (`xml:lang="ara"`, `chapter / section`, `<head>` elements carrying the chapter
  titles) and its English `kit-eng1` (*verified*). `Text.rtl` already returns true for
  `ara` (`packages/scaife-viewer-core/.../collections.py`, covered by
  `sv_pdl/tests/test_rtl.py`).
- A work's versions are listed by the resolver: `Text.versions()` yields the editions
  and translations of the same work; live, `/library/urn:cts:greekLit:tlg0554.tlg001/json/`
  returns `perseus-grc1`, `kit-eng1-high`, `kit-eng1`, `kit-eng1-medium` (*verified*).
- Source files carry editorial markup the typesetting must honour: Chariton's Greek has
  104 `del`/`add`/`gap`/`supplied` elements and `<pb>` page breaks (*verified*);
  Perseus English has `<name>` tags; the Muqaddimah has `<head>`. The reader already
  renders all of this through `sv_pdl/tei.xsl` (`Passage.render()` → `text_html`), so
  the PDF reuses that HTML rather than inventing a second TEI renderer.
- The kit's TEI header (*verified*, Chariton high): `titleStmt` with author, title,
  `editor role="translator"` (kit version and models) and one `respStmt` per model;
  `publicationStmt` with URN, date and the CC BY-SA 4.0 licence; `notesStmt` with a
  prose `note type="quality"` (it leads with the independent reading's figures and the
  relative quality score) and machine-readable `quality-part` measures; `sourceDesc`
  with the print edition's `biblStruct` and the digital source (file, URN, commit);
  `projectDesc` describing the method. Everything a title page and an "About this
  translation" page need is already in the file.
- Word ratio English : source, measured on the Muqaddimah export: 375,963 English words
  for 245,252 Arabic words, 1.53 (*verified*). Greek prose runs about 1.3–1.4 in the
  kit's reports. The translation page of a spread therefore fills before the source
  page does; §4.2 says how the spread is packed and where the white space falls.
- Passage length decides how often a spread has to break inside a passage. A Perseus
  Greek section is short (Chariton 34,733 words in 759 sections, 46 words each;
  Diodorus 1,701 sections in the 14 served books, about 220 words each) and always fits
  a page; a Muqaddimah section averages 230 Arabic words and 350 English words
  (*verified* from the exports), which is about one A5 page of English, so the Arabic
  pair breaks inside passages regularly (§4.2).

## 2. Verified facts: this repo

- Backend pattern for local features: a Django app under `sv_pdl/` (`localdict`,
  `localcomm`, `localaudio`), routes in `sv_pdl/urls.py` declared before the generic
  `library/<urn>/` patterns, tests in `sv_pdl/tests/`, the app listed in `LICENSE`.
- The CTS API in Python: `Text` (`.lang`, `.rtl`, `.label`, `.metadata`,
  `.versions()`, `.toc()` → `RefTree` with `.chunks()` and depth iteration),
  `Passage(text, reference)` (`.content` plain text, `.xml`, `.render()` HTML,
  `.refs`, `.children()`, `.ancestors()`), `default_resolver().getReffs(urn, level=n)`
  for the leaf references (all in `packages/scaife-viewer-core/scaife_viewer/core/cts/`).
- The reader's *Export Passage* widget (`static/src/js/reader/widgets/WidgetPassageExports.vue`)
  already offers `text` and `xml` of the left and right passages through
  `/library/passage/<urn>/{text,xml}/`; it knows `leftPassage` and `rightPassage` from
  the Vuex `reader` state (`static/src/js/vuex/reader/state.js`: `leftText`,
  `rightText`, `leftPassage`, `rightPassage`). The PDF link belongs there.
- The image: `python:3.12-alpine`, dependencies built in a `python-build` stage that has
  `gcc`/`g++`, runtime stage adds only the shared objects `scanelf` finds plus `libgcc`
  and `curl` (`scaife/scaife-viewer-2026-08-10-001/Dockerfile`). No fonts are installed
  in the image; the browser UI uses Noto Serif / Noto Sans from the host or the static
  bundle. Nothing is fetched at runtime; `scripts/fetch-data.sh` clones pinned
  dependencies into `deps/` once, which is where fonts go too.
- Python test runner: `bash scripts/run-tests.sh` (123 unit tests, stack up;
  `--integration` for 160). Golden-file snapshots exist for passage JSON
  (`sv_pdl/tests/golden/`, `scripts/capture-golden.sh`).
- `RateLimitMiddleware` limits every path to 200 requests per minute per IP; a PDF
  request is one request, so no change is needed, but a build takes seconds, not
  milliseconds (§5).
- On this host neither Typst, WeasyPrint, XeLaTeX nor pandoc is installed (*verified*);
  `Noto Serif` and `Noto Naskh Arabic` are (*verified*, `fc-list`), no Gentium.

## 3. Engine choice

A facing-page edition has one hard requirement the two-column design did not: before a
spread can end, the typesetter must know how much of the remaining text fits on *each*
side, so that both pages carry the same passages and the overflow of a long passage is
cut on both sides at the right place. The engine therefore has to **measure** passages
during layout, or the app has to estimate and re-render until the page count comes out.

| | Typst | WeasyPrint | XeLaTeX + reledpar | ReportLab |
|---|---|---|---|---|
| Measuring content height during layout | yes (`measure` inside `layout`/`context`) | no: estimate from characters, verify by rendering, repeat | reledpar synchronises facing pages by design | manual, no shaping |
| Shaping, bidi, Arabic, polytonic Greek | yes (rustybuzz) | yes (Pango) | yes | no |
| Running heads, outline, page refs | yes | yes (CSS Paged Media) | yes | by hand |
| Footprint in the image | one static binary, about 30 MB (musl build) | pip wheel + `pango`, `fontconfig` | TeX Live, 1–2 GB | small |
| Speed on a 1,700-passage work | seconds | minutes, times the number of verify passes | minutes | fast |
| Fits the stack | binary called from Python, template in the repo | Python | third toolchain | Python |

**Typst.** Measuring inside the layout makes the spread packing exact and deterministic
in one pass; the whole of Diodorus should typeset in seconds, which also makes the
on-demand design feel instant for most works. The template is a text file a designer
can edit. Its cost is a second toolchain in the image (a pinned static binary, fetched
once like the other dependencies) and the claims in §8 that the prototype must confirm.
**WeasyPrint** is the fallback: the same passage data rendered through HTML, spreads
packed in Python from a character-count estimate at 90 % of the page, then rendered,
pages checked against the expected count, and the offending spreads tightened until
parity holds. It works, but it is iterative and approximate where Typst is exact.
reledpar is the classical answer and does the synchronisation natively, but TeX Live in
the image and its known trouble with Arabic rule it out for this stack.

## 4. The product

### 4.1 Page

- **5.5 × 8.5 in portrait ("half Letter") by default** since 2026-12-12, the user's decision
  for print on demand: it is the Amazon KDP trim size nearest A5 on the US store (A5 is a
  custom size there); A5 (148 × 210 mm) stays selectable (`PDF_PAGE=a5`). Both are near the
  Loeb proportion (Loeb is 108 × 165 mm) and give a line of about 50 characters at 10.5 pt;
  two pages side by side are one landscape sheet: printed two-up, or read in a viewer's
  two-page mode, every sheet shows one spread, source left and translation right. A4 portrait
  is not offered: a 55-character line on A4 leaves half the page empty, and a longer line
  reads badly.
- **Margins for binding:** no margin under half an inch on any side (`printrules.MARGIN_MIN_IN`:
  the rule several print-on-demand services share; the user's rule, 2026-12-22). Inner as the page
  count requires (KDP's bands, `printrules.gutter_mm`: 0.375 in to 150 pages, 0.5 to 300, 0.625 to
  500, 0.75 to 700, 0.875 to 828, plus 1 mm, the first band lifted to the half inch; the build
  typesets, counts and typesets again until the margin matches the count); the margins derived
  from the half inch (`printrules.margins_mm`, written as `meta.margins` for the template): inside
  and outside equal, the text block centred (the user's rule, 2026-12-22: with the gutter alone
  inside, a Greek verso sat against the spine and its English recto against the fore-edge), each
  the larger of the gutter and 20.7 mm (the passage numbers live in the outer one, in a 6 mm
  column beginning at the 12.7 mm safe edge and ending 2 mm before the text; a number wider than
  the column breaks at its dots and dashes, then anywhere), top 22.7 mm (the running head sits in
  it, raised 5 mm above the text block, its top still under the safe edge), bottom 18 mm. Text
  block about 98 × 175 mm, 93 mm wide for a book in the widest gutter band. Every finished file is measured against the rule
  (`build.ink_margins_in`, pdftotext's word boxes, per side over all pages) and a breach makes it
  "not printable" in its report (`printrules.margin_faults`).
- **Running heads**, 8.5 pt small caps, centred, always one line (a second would rise into the
  half-inch safe edge): verso the author and work (`CHARITON · CHAEREAS AND CALLIRHOE`), recto the
  reference range of the spread (`BOOK 1 · 1.1–1.4`), from the first and last passage on the page;
  a label wider than the room between the page-number columns is shortened by rule, the verso to
  the title and then to the author, the recto to the range alone and then to its start; when not
  even the shortest form fits (a lexicon's entry names as division ids) the label is left out and
  the page number stays; never set smaller. Page numbers at
  the outer top corner in a fixed column. **One arabic sequence from the title page, which is page 1 and a
  recto** (decided 2026-12-02); the front matter carries page numbers but no running
  head; a blank page is truly blank, as in print.
- **Parity.** Odd pages are rectos (right), even pages versos (left), from page 1 on.
  The source is always on an even page, the translation on the odd page facing it; the
  front matter ends with a blank verso when needed so the first text spread opens on an
  even page. A book starts on a fresh spread, so a book end leaves a blank recto or a
  blank spread when needed, as in print.
- **Two print outputs** from the same pages, chosen in the URL:
  - `pages` (default): the pages in reading order, one per PDF page, for a print
    shop (perfect or sewn binding; no bleed or crop marks are needed for a text-only
    trim) and for a viewer's two-page mode, which shows the spreads;
  - `sheets`: A4 landscape sheets each carrying one spread, verso on the left half,
    recto on the right, for duplex printing at home: sheet 1 front shows a blank left
    half and the title page on the right, its back shows pages 2 and 3, and so on, so
    the printed stack reads as spreads and can be cut and bound. Imposed from the
    `pages` file with `pypdf` (§5.1), never typeset twice.

**Print on demand (Amazon KDP's paperback rules, checked 2026-12-12; `printrules.py` holds the
figures).** The files are single 5.5 × 8.5 in pages, one size and orientation throughout, PDF
1.7 from Typst, not encrypted, no images, Gentium Plus embedded (as a subset, which KDP accepts;
it recommends full embedding), no bleed, nothing nearer the trim than half an inch on any side
(measured on every file; KDP's own 0.25 in is the loosest of the services'), the
inside margin by page count as above. KDP prints 24 to 828 pages: a book short of 24 ends with
pages saying "This page intentionally left blank.", as many as bring it to 24 (the user's rule,
2026-12-12: such a page is not blank, so KDP's limit of ten blank pages at the end does not apply;
193 of the OGA set's 448 books were under 24 pages); a
book over 828 pages is also built as volumes of about equal length, as few as keep each under the
limit, cut before its division starts (`plan_volumes`), each a book with its own title page,
contents, margin and cover (8 of the 448). Punctuation never hangs past the text's edge (Typst's
overhang is off): the gutter is measured to the ink. Every printable
file has a plain cover (`typst/cover.typ`, the geometry from `build.cover_data`): one page of
back, spine and front with 0.125 in bleed, white, black type, text 0.5 in inside the trim (the same half inch), the
back's 2 × 1.2 in barcode corner left white, the spine 0.002252 in a page, spine text only
from 79 pages and only where 7.5 pt type fits between the spine's edges with 0.0625 in to spare,
never set smaller. The cover is not an image: no DPI question arises.

### 4.2 Spreads and alignment

- **Unit:** the deepest citation level the two editions share (section for Chariton,
  chapter for Caesar, section for the Muqaddimah), computed from the two `refsDecl`s,
  never assumed. Inside a unit the two texts are not aligned (decided 2026-12-02: the
  passage, which the files fix exactly, is the unit, and inferred sentence pairs have no
  place in an edition whose other figures are measured).
- **Packing.** Passage by passage, the engine measures the next passage at the text-block
  width on each side and adds it to the spread while it fits on both pages. When it
  fits on neither or only one:
  - a passage shorter than 40 % of a page on both sides moves whole to the next spread
    and both pages end with white space (this is what every spread end in a Loeb looks
    like);
  - a longer passage is **split**: each side is filled to the foot of its page, the cut
    found by measuring progressively shorter prefixes of the passage at word
    boundaries, and the remainders open the next spread, the two sides realigning at the
    next passage boundary. A split is marked by nothing but the absence of a passage
    number at the top of the next spread; this is the Loeb convention, and it is how the
    Muqaddimah's long sections (§1) will mostly set.
- **Passage numbers** in the outer margin of both pages, 7.5 pt grey, level with the
  passage's first line: `1.3`. On the recto the same number, so a reader finds the
  passage on either page without turning. The number has a column of its own in the
  margin (`num-w`: from the half-inch safe edge to 3 mm before the text): a long
  reference (a range `7.52–7.157`, a named part `propositiones.1`) breaks after its dots
  and dashes, a part still wider than the column breaks anywhere, at the same 7.5 pt (no
  type size ever changes to make something fit: the user's rule), so no number reaches the
  edge or the half inch the print-on-demand services keep clear. A word longer than a line can
  hold (no Greek hyphenation exists in Typst) carries soft hyphens after every ten characters
  (`markup.breakable_words`), so it breaks at the margin with a hyphen rather than run into the
  gutter; shorter words are never touched. Where the source is deeper than the shared
  unit (Caesar), its child numbers are set inline as small raised figures before each
  child's first word.
- **Missing unit on one side** (a translation that skips a passage, or a source lacuna):
  the number and a grey `—` stand on that page at the passage's place, and the build
  report (§5) lists the reference. Alignment is never repaired by guessing; the one case
  closed up is the one the file states: a translation passage whose TEI `corresp` names
  the source passages it covers (the translate_kit serves a speech the model rendered in
  fewer lines than it has under its first line, naming the rest) takes those passages'
  units into its own, the number set as the range (`35–37`), and the report counts them
  (`covered_right`). A scheme declared shallower than the text (a leaf whose rendering holds
  numbered divisions, De morbis' book/chapter declared as one level) is followed down to the
  divisions, which name the levels (`undeclared_left`, `undeclared_right`).
- **Headings** (`<head>`, the Muqaddimah's chapter titles) are set on the page that has
  them, 13 pt, with a 2-line space above; a book boundary starts a new spread with the
  unit label and number (`Book 2`) on both pages, in English on the translation side
  and, when the source edition has no heading of its own, as the bare number on the
  source side (nothing is invented in the source language).
- **Verse** (line-cited both sides, e.g. the kit's Theocritus and Aristophanes): the
  unit is the line; lines are never split; line numbers every fifth line in the margin;
  the two pages fall out of step by at most a few lines where the translation runs
  longer, and realign at every spread.

### 4.3 Type

- **Every character sets.** Gentium Plus lacks the symbols some editions use (∠ in the
  geometers, ═, ✶, ⊙, 𝒢: 101 distinct characters in the OGA set, found by setting every
  non-ASCII character of the set in Typst and reading the page back); DejaVu Sans and Noto
  Sans Math are mounted beside it as fallback fonts, and Typst takes such a glyph from them.
  The brackets some editions set from the CJK block (〈 〉, 『 』, ［ ］), which no mounted font
  has and whose full-width advance ran the line past the margin, become the angle, corner and
  square brackets of the same meaning that Gentium has (`markup.GLYPHS`); the fullwidth forms of
  the printable ASCII characters (U+FF01–FF5E) and the ideographic space, which no mounted font
  has either and whose em-wide box Typst shrinks at a line's end as CJK punctuation so that the
  word's box runs past the inside margin, fold to their plain counterparts (`markup.WIDE`).
- **A lacuna row wraps.** An editor's row of spaced dots (". . . . . .", Damigeron's lapidary)
  has no break opportunity under Unicode line breaking (LB13: no break before a full stop, even
  after a space), so it ran past the margin on one line; a zero-width space after each space in a
  run of three or more dots allows the breaks and shows nothing (`markup.breakable_dots`).

- **One serif family for Greek, Latin and English** so the volume reads as one edition:
  *Gentium Plus* (SIL OFL; full polytonic Greek, Latin with all diacritics, a book face
  made for exactly this). The two texts are told apart by the page they sit on, not by
  face. Fallback chain `Noto Serif` for anything Gentium lacks.
- **Arabic:** *Amiri* (OFL, Naskh designed for classical book text), fallback
  `Noto Naskh Arabic`. Arabic at 12.5 pt for the same optical size as 10.5 pt Latin
  script; the Arabic page is set right to left, its passage numbers in its outer margin
  like any verso's.
- **Sizes and leading:** body 10.5 / 14 pt, one size on both pages (the translation's
  extra length goes into white space at the foot of the source page, where a reader's
  eye rests, not into a smaller face); passage numbers 7.5 pt, running heads 8.5 pt
  small caps, headings 13 pt.
- **Hyphenation and justification:** English and Latin justified and hyphenated (Typst
  ships patterns for both); Greek justified without hyphenation if the measured word
  spacing stays within bounds at a 115 mm line, else ragged-right (no polytonic patterns
  exist; §8); Arabic justified, never hyphenated.
- **Editorial marks** come from the reader's renderer, turned into Typst markup by the
  cleaner: `[…]` supplied, `⟨…⟩` added, `†…†` corrupt, `del` struck through, `gap` as
  `[…]`, all in the source's own face. `<pb>` page breaks of the print edition appear
  as a thin marginal `p. 3` below the passage number if the prototype finds room;
  otherwise they are dropped.
- **Colour:** black text, 50 % grey numbers and running heads, nothing else.

### 4.4 Front matter

- **Names in English.** The title page and the cover name the work and the author in English
  where the translation's header gives them (`title`/`author` with `xml:lang="eng"`, from the
  translate_kit's title stage: the clone's catalogue names rendered by the model), else the
  work's English title from `__cts__.xml`, else the catalogue's labels; the catalogue's title
  stands in grey beneath the English one (`header.english_names`, `header.work_title_en`).

1. **Title page, page 1, recto**: author; work title; "Greek text" / "Latin text" /
   "Arabic text" with the print edition from `sourceDesc/biblStruct` (editor, series,
   publisher, place, year); "English translation" with the translator
   (`editor role="translator"`), for the kit "translate_kit 1.3.0 with gemma4:31b,
   granite4.1:30b, muse-glimmer:latest".
2. **Imprint, page 2, verso**: the two editions' URNs, the licence of each, the source
   files and their commit, "Generated from the local Scaife Viewer on <date>".
3. **About this translation** (kit translations only, from page 3): the
   `note type="quality"` text verbatim, then the `projectDesc`. A university reader who
   asks how good the translation is finds the kit's own answer here, with its figures and
   the score, never a verdict (the kit's rule).
4. **Contents**: books and chapters with the page of the spread they open on, also set
   as PDF bookmarks so the outline works in any viewer; a blank verso after it when
   needed so the text opens on an even page facing its translation.

### 4.5 Metadata and naming

- PDF title `<Author>, <Work> — <source label> with <translation label>`, author, subject
  (the two URNs), keywords (languages, licence), creation date; `lang` of the document
  set to the translation's language.
- File name `<textgroup>.<work>.<left-version>+<right-version>.pdf`, e.g.
  `tlg0554.tlg001.perseus-grc1+kit-eng1-high.pdf`.
- PDF/A-2b if Typst's `--pdf-standard a-2b` produces it without dropping fonts (§8);
  otherwise plain PDF 1.7 with embedded fonts.

### 4.6 Single-text PDF

The same builder with no right edition gives a one-language volume, source or
translation alone, same page, running heads and front matter, text on every page. It
costs nothing extra and makes the widget's offer complete.

## 5. Design of the code

### 5.1 Django app `sv_pdl/localpdf`

- `align.py`: `shared_depth(left_text, right_text)` from the two citation schemes;
  `units(left_text, right_text)` → list of `(reference, left_passage|None,
  right_passage|None, children)`; pure functions over `Text`/`Passage`, no I/O of its
  own, unit-testable with fakes.
- `markup.py`: turns each passage's `text_html` (the reader's rendering through
  `sv_pdl/tei.xsl`) into Typst markup: unwraps the `<t>` token elements and
  `<text-part>` wrappers, maps the editorial marks of §4.3, escapes Typst's special
  characters, keeps `<head>` and `<pb>` as tagged items; tested against the golden
  passage JSON.
- `header.py`: reads `teiHeader` with `lxml` from the edition file the resolver knows
  (title, author, translator, editions, licence, quality note, project description).
- `document.py`: writes `work.typ` from the template `localpdf/edition.typ` and a
  `passages.json` (one record per unit: reference, label path, source markup,
  translation markup, children, heads). The template holds all of §4: page geometry,
  fonts, heads, the packing routine (`measure` of each side at the text-block width,
  the 40 % rule, the prefix search for a split), the front matter and the outline. The
  Python side never decides a page break.
- `render.py`: `typst compile --font-path /opt/scaife-viewer/fonts --root <build dir>
  work.typ out.pdf` under a timeout, `--pdf-standard` per settings; stderr captured
  into the report.
- `impose.py`: the `sheets` output of §4.1 from the `pages` PDF with `pypdf`: an A4
  landscape sheet per spread, page 2k scaled 1:1 on the left half and page 2k+1 on the
  right, page 1 alone on the right of the first sheet, the last sheet's empty half left
  blank; cached beside the pages file under its own key.
- `cache.py`: key = sha256 of (left URN, right URN, the two files' mtimes and sizes,
  template version), so a re-export of either edition (the queue's audits re-export
  with the independent reading) makes the old PDF stale by itself; file under
  `/sv-data/pdf/<key>.pdf` with `report.json` beside it (unit count, missing units,
  split passages, page count, build seconds) and a `.building` marker while a build
  runs so two requests build once; least-recently-served files evicted above
  `PDF_CACHE_MAX_MB` (default 1024). `/sv-data` is already the writable volume.
- `build.py`: a build that the prototype shows to finish within `PDF_SYNC_SECONDS`
  (default 20) for a work of that size runs inside the request; longer works run in a
  daemon thread of the gunicorn worker (one build at a time per container, a queue of
  pending pairs; a stale `.building` marker older than `PDF_BUILD_TIMEOUT`, default 30
  minutes, is treated as absent).
- `views.py`: `GET /library/pdf/<left_urn>/with/<right_urn>/` and
  `GET /library/pdf/<left_urn>/`, version-level URNs only (a reference in the URN is a
  400: whole works only), `?output=pages|sheets` (default `pages`). Cached or built within the budget → `FileResponse`,
  `Content-Disposition: attachment`, the §4.5 name. Otherwise a small HTML waiting page
  (`202`, `Refresh: 15`) that says what is being built and reloads until the file is
  ready, then downloads it. `GET …/status/` gives the same as JSON for the widget.
- `management/commands/build_pdfs.py`: `--all-kit` warms the cache for every
  translation whose version label starts with `kit-`, with its source edition; `--urn …
  --with …` for one pair; optional, never run at boot, documented for a host that wants
  every download instant.
- Settings: `PDF_CACHE_DIR`, `PDF_CACHE_MAX_MB`, `PDF_SYNC_SECONDS`,
  `PDF_BUILD_TIMEOUT`, `PDF_PAGE` (half Letter / A5), `PDF_FONT_DIR`, `PDF_TYPST_BIN`.

### 5.2 Frontend

`WidgetPassageExports.vue` gains a line per side block: when a right passage is open,
`Whole work as PDF: <left label> with <right label>`; when one text is open, `Whole
work as PDF` for the text alone plus `with <translation label>` for each other version
of the work (from `text.versions`, already fetched for the version selector). Each link
opens the view of §5.1: a download, or for the longest works the waiting page, which
the widget announces as `(builds on first request)`. Links only; no new Vuex state.

### 5.3 Image and dependencies

- Typst: `scripts/fetch-data.sh` fetches the pinned release archive for the host's
  architecture (`x86_64-unknown-linux-musl` or `aarch64-unknown-linux-musl`, URL and
  sha256 pinned) into `deps/typst/`; the Dockerfile copies the binary to
  `/opt/scaife-viewer/bin/typst`. `requirements.txt` gains `pypdf==<pinned>` (pure
  Python) for the sheet imposition and the tests; `lxml` is already present through
  MyCapytain.
- Fonts: the same script fetches the Gentium Plus and Amiri release archives (pinned
  URL and sha256 each) into `deps/fonts/`, the Dockerfile copies them to
  `/opt/scaife-viewer/fonts/`; `LICENSE` and `templates/licenses.html` gain a "Fonts
  and tools" table (OFL 1.1 text included; Typst is Apache 2.0).
- `SBOM` refresh (`scripts/sbom-refresh.sh`) after the pins.

## 6. Implementation steps

1. **Host prototype (1 day).** `edition.typ` and a standalone script against the
   mounted files for Chariton (grc + kit high), Caesar book 1 (lat + eng2) and the
   Muqaddimah's first chapter (ara + eng): produce the three PDFs, read them on screen
   in two-page view and printed two-up on A4, check every spread carries the same
   passages on both pages, measure seconds and peak memory for the whole of Chariton and
   of Diodorus high, and settle §8. Keep the template, the script and the sample PDFs
   under `docs/pdf-prototype/`.
2. **App (2 days).** `align`, `markup`, `header`, `document`, `render`, `cache`,
   `build`, views, routes, settings, command; unit tests (§7) green.
3. **Widget (½ day).** Links in `WidgetPassageExports.vue`; jest spec.
4. **Image (½ day).** Typst and fonts fetched and copied, licences, SBOM;
   `bootstrap.sh` rebuild.
5. **Docs and tests (1 day).** README section "PDF export" (what, where, the Loeb
   layout, limits, the command), integration test rendering one real work, `LICENSE`
   entries.

Worst reasonable case two weeks if the prototype rejects Typst and the WeasyPrint
estimate-and-verify fallback of §3 is built instead (the passage data and the Python
side are unchanged; the template and `render.py` differ).

## 7. Tests

- `test_localpdf_align.py`: shared depth for equal and unequal schemes; units for a
  whole work; a unit missing on one side; children listed for the deeper side; verse
  texts. Fakes for `Text`/`Passage`, no stack needed.
- `test_localpdf_markup.py`: the cleaner on the golden passage HTML (no `<t>` left,
  marks mapped, Typst specials escaped, `head` and `pb` tagged); title page fields read
  from a kit header and a Perseus header fixture.
- `test_localpdf_document.py`: `passages.json` for a small invented pair; the template
  compiles with Typst on a 2-unit document and the PDF has 2 front-matter pages plus one
  spread (page count read back with `pypdf`); a unit longer than a page on one side
  yields a split and keeps parity (page count even, numbers on the right pages); a
  missing unit yields the `—` and a report entry.
- `test_localpdf_impose.py`: a 7-page invented `pages` PDF imposes to 4 A4 landscape
  sheets with page 1 alone on the right of the first, pages 2 and 3 side by side on the
  second, the last sheet's right half blank; page boxes checked with `pypdf`.
- `test_localpdf_views.py`: routes wired before the generic library patterns
  (`test_offline_wiring` pattern); cache hit serves without a build; a long work's miss
  returns the `202` waiting page and queues one build for two concurrent requests; a
  URN with a reference is a 400; a changed edition file misses the cache; eviction above
  `PDF_CACHE_MAX_MB`; a stale `.building` marker older than the timeout is ignored;
  file name and headers.
- `test_localpdf_render.py` (integration): build Chariton whole with the pair and read
  the result back with `pypdf` (even page count, page 1 the title page, the first text
  spread on an even page with the Greek first word there and the English first word on
  the facing odd page, title metadata); the `sheets` output has half the page count
  rounded up and A4 landscape boxes; build one Muqaddimah
  chapter and check the Arabic glyphs are present in the extracted text (shaping ran)
  and the Arabic pages are the even ones.
- Budget asserted in the integration test: Chariton whole in under 20 s on the
  reference machine; the prototype's Diodorus figure sets `PDF_SYNC_SECONDS`.

## 8. Open / to verify in the prototype

- **Typst's measuring inside layout** at the scale needed: one `measure` per passage
  per side plus a prefix search for each split, over 1,700 passages, in acceptable
  time; and that `measure` at the text-block width agrees with the height the page then
  actually uses (same fonts, same justification, same hyphenation), so that a packed
  spread never overflows. If it can overflow by a line, the packing works at 98 % of the
  page and the test for parity (§7) is the guard.
- The static musl build of Typst for both architectures the image supports, and
  `--pdf-standard a-2b` keeping embedded fonts and the outline.
- Arabic in Typst: `text(dir: rtl, lang: "ar")` shaping with Amiri; passage numbers in
  the outer margin of an RTL page; justified Naskh at a 115 mm line, or `start`
  alignment if the spacing is poor.
- Greek justified versus ragged-right at 115 mm without hyphenation; whether
  `lang: "grc"` selects Gentium's Greek Extended glyphs without a fallback step.
- The 40 % rule for moving a passage whole versus splitting it, read on the three
  prototypes: too small and spreads end ragged, too large and the Muqaddimah splits
  almost everywhere.
- Verse unit (line versus chunk) on the Idylls and the Acharnians, and how far the two
  pages may fall out of step before a spread should end early.
- The `<pb>` marginal note: room under the passage number in an 18 mm margin.
- Alpine or vendored fonts (`font-gentium-plus`, `font-amiri` as apk packages at the
  pinned release, if they exist) versus the release archives.
- Which query key the reader uses for the right-hand text in its URL (the Vuex action
  takes `rightUrn` from the route), so the widget's links can reproduce the open pair.
- Perseus translations whose chapter numbering departs from the source (the build
  report's missing-unit list will show them; the first `build_pdfs --all-kit` is the
  survey).
