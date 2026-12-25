# PDF export prototype (host side)

The step-1 prototype of `PDF-EXPORT-PLAN.md` §6: `extract.py` turns two TEI editions into the
`passages.json` the template reads (words per shared-depth unit, no stylesheet), and
`edition.typ` is the first facing-page template. The app's template,
`scaife/scaife-viewer-2026-08-10-001/sv_pdl/localpdf/typst/edition.typ`, supersedes it;
this copy stays as the record of what was measured (2026-12-02, Typst 0.15.1,
`--font-path deps/fonts --ignore-system-fonts`): Chariton whole 0.96 s and 233 pages,
Caesar book 1 1.1 s, the Muqaddimah whole 34 s, 2.2 GB and 1,475 pages, Diodorus (the
fourteen high books in `perseus-grc6`) 2.5 s and 499 pages, no spread with the two
pages out of step.

    python3 -I extract.py SOURCE.xml TRANSLATION.xml passages.json [BOOK]
    deps/typst/bin/typst compile --font-path deps/fonts --ignore-system-fonts edition.typ out.pdf
