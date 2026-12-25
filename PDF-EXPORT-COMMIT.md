# How to commit the PDF export (for the user; nothing here has been committed)

The working tree holds two kinds of uncommitted change: your earlier work (kit-texts mount,
RTL, indexer prefix and skip tests, the Latin audio proposal, bootstrap and manifest edits)
and the PDF export. They share four files, so the PDF export is staged with `git add -p`
on those and `git add` on the rest. Nothing under `deps/` or `sv-data/` is tracked (both are
in `.gitignore`): the Typst binary, the fonts and the built PDFs stay out of git.

## 1. Check first (stack up)

    bash scripts/run-tests.sh                                   # unit suite, all green
    bash scripts/run-tests.sh --integration sv_pdl.tests.test_localpdf_render   # Chariton and the Muqaddimah through Typst
    git status --short                                          # what is below, nothing else surprising

Open <http://localhost:8000/reader/urn:cts:greekLit:tlg0554.tlg001.perseus-grc1:1.1.1/>,
"Export Passage" → "Whole work as PDF · with kit high", and read a spread of the file.

## 2. Your earlier work first (its own commit, your words)

    git add -p README.md                                        # every hunk EXCEPT the two marked PDF below
    git add -p scaife/scaife-viewer-2026-08-10-001/deploy/docker-compose.override.local.yml   # the kit-texts hunk, not the typst/fonts hunk
    git add bootstrap.sh scaife/scaife-viewer-2026-08-10-001/data/content-manifests/local.yaml \
        scaife/scaife-viewer-2026-08-10-001/packages/README.md \
        scaife/scaife-viewer-2026-08-10-001/packages/scaife-viewer-core/scaife_viewer/core/cts/collections.py \
        scaife/scaife-viewer-2026-08-10-001/packages/scaife-viewer-core/scaife_viewer/core/indexer.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_indexer_skip.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_indexer_prefix.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_rtl.py LATIN-AUDIO-PROPOSAL.md
    git commit

## 3. The PDF export

New files, whole:

    git add PDF-EXPORT-PLAN.md docs/pdf-prototype \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/localpdf \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_align.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_markup.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_header.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_impose.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_views.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_document.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_localpdf_render.py \
        scaife/scaife-viewer-2026-08-10-001/test/WidgetPassageExports.spec.js

Changed files whose every hunk is the PDF export, whole:

    git add LICENSE scripts/fetch-data.sh \
        scaife/scaife-viewer-2026-08-10-001/requirements.txt \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/settings.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/urls.py \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/templates/licenses.html \
        scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/test_offline_wiring.py \
        scaife/scaife-viewer-2026-08-10-001/static/src/js/reader/widgets/WidgetPassageExports.vue

Shared files, the PDF hunks only (`git add -p`, answer `y` to these, `n` to the rest):

- `README.md`: the features-table row beginning `| **PDF export**` and the whole
  `## PDF export` section before `## Audio`.
- `deploy/docker-compose.override.local.yml`: the hunk that mounts
  `deps/typst/bin:/opt/typst:ro` and `deps/fonts:/opt/fonts:ro`.

Then:

    git rm --cached -q PDF-EXPORT-COMMIT.md 2>/dev/null; rm PDF-EXPORT-COMMIT.md     # this file is scaffolding
    git commit -F - <<'MSG'
    Facing-page PDF export: a whole work as a printed book, source left, translation right

    - sv_pdl/localpdf: Django app (align, markup, header, document, render, impose,
      cache, build, views, the build_pdfs command) and the Typst template that packs
      the spreads by measuring every passage on both sides; built on demand into
      /sv-data/pdf, keyed by the editions' files, bounded by PDF_CACHE_MAX_MB
    - routes /library/pdf/<edition>/[with/<translation>/] and /status/, ?output=pages|sheets
    - Export Passage widget: "Whole work as PDF" links, with a jest spec
    - Typst 0.15.1 and the Gentium Plus and Amiri fonts fetched by scripts/fetch-data.sh
      (pinned releases, sha256-checked) and mounted at /opt/typst and /opt/fonts;
      pypdf for the sheets output and the tests
    - tests: alignment, markup, header, imposition, views and cache, the template
      through Typst, and an integration test on Chariton and the Muqaddimah
    - README "PDF export", the licences page and LICENSE; PDF-EXPORT-PLAN.md records
      the design and the measurements; docs/pdf-prototype the host prototype

    Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
    MSG

## 4. After the commit

A fresh clone needs `bash scripts/fetch-data.sh` once more (it now fetches Typst and the
fonts) and a container recreate (`bash bootstrap.sh`) for the new mounts; `README.md`
"PDF export" says so. The SBOM's next refresh picks up `pypdf` and the Typst binary.
