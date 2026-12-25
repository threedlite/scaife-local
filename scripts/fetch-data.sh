#!/usr/bin/env bash
# Fetch all external dependencies needed by bootstrap.sh:
#   deps/                — Perseus/Alpheios/Open-Commentaries source repos, the Typst binary and the fonts
#   data-sources/        — the text corpora named in corpora.conf (SCAIFE_DATA_SOURCES names another place)
#
# All clones are shallow (--depth=1). Idempotent — re-running skips anything already present, so the
# corpora on a machine that has them (with the translate_kit's translations in them) are never touched.
#
#   bash scripts/fetch-data.sh           # fetch what is missing
#   bash scripts/fetch-data.sh --plan    # print which corpus goes where, from which repository, and stop
#
# corpora.conf (at the repository root; SCAIFE_CORPORA_CONF names another file) has one corpus per line,
# `<directory> <git url> [<branch or tag>]`; `#` starts a comment; a URL of `-` leaves the corpus out. The file in
# the repository names the upstream repositories, which hold the Greek without translations; a deployment of the
# product points it at the repositories the translations were published in (README "Deploying the product
# elsewhere").
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
DATA_SOURCES="${SCAIFE_DATA_SOURCES:-$REPO_ROOT/data-sources}"
CONF="${SCAIFE_CORPORA_CONF:-$REPO_ROOT/corpora.conf}"
[ -f "$CONF" ] || { echo "ERROR: $CONF is missing (the list of text corpora to fetch)" >&2; exit 1; }

corpora() {   # the conf's lines as "dir url ref", comments and blank lines dropped
  sed 's/#.*//' "$CONF" | awk 'NF >= 2 { print $1, $2, (NF >= 3 ? $3 : "") }'
}
if [ "${1:-}" = "--plan" ]; then
  while read -r dir url ref; do
    if [ "$url" = "-" ]; then echo "  leave out  $DATA_SOURCES/$dir (no repository named)"
    elif [ -d "$DATA_SOURCES/$dir" ] && [ -n "$(ls -A "$DATA_SOURCES/$dir" 2>/dev/null)" ]; then echo "  present    $DATA_SOURCES/$dir"
    else echo "  clone      $DATA_SOURCES/$dir  <-  $url${ref:+ ($ref)}"; fi
  done < <(corpora)
  exit 0
fi

mkdir -p deps "$DATA_SOURCES"

clone_shallow() {   # url dest [branch-or-tag]
  local url="$1"
  local dest="$2"
  local ref="${3:-}"
  if [ -d "$dest/.git" ] || [ -d "$dest" ] && [ -n "$(ls -A "$dest" 2>/dev/null)" ]; then
    echo "  skip  $dest (already present)"
    return 0
  fi
  echo "  clone $url${ref:+ ($ref)}"
  if [ -n "$ref" ]; then git clone --depth=1 --quiet --branch "$ref" "$url" "$dest"; else git clone --depth=1 --quiet "$url" "$dest"; fi
}

echo "==> deps/  (Morpheus + LSJ TEI + Open-Commentaries)"
clone_shallow https://github.com/perseids-tools/morpheus-perseids.git         deps/morpheus-perseids
clone_shallow https://github.com/perseids-tools/morpheus-perseids-api.git     deps/morpheus-perseids-api
clone_shallow https://github.com/PerseusDL/lexica.git                          deps/lexica
clone_shallow https://github.com/Open-Commentaries/homer.opencommentaries.org.git      deps/homer.opencommentaries.org
clone_shallow https://github.com/Open-Commentaries/pausanias.opencommentaries.org.git  deps/pausanias.opencommentaries.org
clone_shallow https://github.com/Open-Commentaries/pindar.opencommentaries.org.git     deps/pindar.opencommentaries.org

echo
echo "==> $DATA_SOURCES  (the text corpora of $CONF)"
while read -r dir url ref; do
  if [ "$url" = "-" ]; then echo "  leave out  $dir (no repository named)"; continue; fi
  clone_shallow "$url" "$DATA_SOURCES/$dir" "$ref"
done < <(corpora)

echo
echo "==> deps/typst, deps/fonts  (facing-page PDF export: Typst + Gentium Plus + Amiri)"
# Pinned releases, verified by sha256; the archives stay beside what they unpack so a
# re-run only checks them. The Typst binary is a static musl build for this machine.
sha256_ok() {       # file sha256  (macOS has shasum, not sha256sum)
  if command -v sha256sum >/dev/null 2>&1; then echo "$2  $1" | sha256sum --check --status
  else [ "$(shasum -a 256 "$1" | cut -d' ' -f1)" = "$2" ]; fi
}
fetch_checked() {   # url dest sha256
  if [ -f "$2" ] && sha256_ok "$2" "$3"; then echo "  skip  $2 (present, hash ok)"; return 0; fi
  echo "  fetch $1"
  curl -fsSL -o "$2" "$1"
  sha256_ok "$2" "$3" || { echo "ERROR: $2 does not match its pinned sha256" >&2; rm -f "$2"; exit 1; }
}
TYPST_VERSION=v0.15.1
case "$(uname -m)" in
  x86_64)  TYPST_ARCH=x86_64;  TYPST_SHA=a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c ;;
  aarch64|arm64) TYPST_ARCH=aarch64; TYPST_SHA=5aa8d74a3d906e60ea12a66ac2f37f8eef1b14cbad7182a745e393a10c23dcee ;;
  *) echo "ERROR: no pinned Typst build for $(uname -m)" >&2; exit 1 ;;
esac
mkdir -p deps/typst/bin deps/fonts
fetch_checked "https://github.com/typst/typst/releases/download/${TYPST_VERSION}/typst-${TYPST_ARCH}-unknown-linux-musl.tar.xz" \
  "deps/typst/typst-${TYPST_ARCH}-unknown-linux-musl.tar.xz" "$TYPST_SHA"
if [ ! -x deps/typst/bin/typst ]; then
  tar -xJf "deps/typst/typst-${TYPST_ARCH}-unknown-linux-musl.tar.xz" -C deps/typst
  cp "deps/typst/typst-${TYPST_ARCH}-unknown-linux-musl/typst" deps/typst/bin/typst && chmod 755 deps/typst/bin/typst
fi
fetch_checked "https://software.sil.org/downloads/r/gentium/GentiumPlus-6.200.zip" deps/fonts/GentiumPlus-6.200.zip \
  9b21103b79961149b6508791572acb3b2fe7eb621474c57d5e4ee37e76d7b073
fetch_checked "https://github.com/aliftype/amiri/releases/download/1.003/Amiri-1.003.zip" deps/fonts/Amiri-1.003.zip \
  81af0aff7d2086d8af24cea7202f7546130997982534691373485cd96744d05e
[ -d deps/fonts/GentiumPlus-6.200 ] || python3 -I -m zipfile -e deps/fonts/GentiumPlus-6.200.zip deps/fonts
[ -d deps/fonts/Amiri-1.003 ] || python3 -I -m zipfile -e deps/fonts/Amiri-1.003.zip deps/fonts

echo
echo "==> total footprint:"
du -sh deps "$DATA_SOURCES" 2>/dev/null | awk '{printf "  %-16s  %s\n", $2, $1}'
echo "done."
