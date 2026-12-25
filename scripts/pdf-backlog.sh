#!/bin/bash
# Build a PDF set's backlog beside the viewer (README "PDF export"): the books a build-code change made
# stale (every book, after a change to the template or the print rules) or translations still without a
# book, in side containers on the viewer's own image, volumes, network and environment, so the
# translate_kit's queue, whose refresh builds under a time budget, is not held. The pipeline runs it:
# the queue's refresh launches it when its budgeted build left books deferred (`viewer.pdf_backlog` in
# the kit's runqueue.py), and start-stack.sh and stop-stack.sh wait for it before a bootstrap or a stop takes the texts away
# from under the builds. By hand:
#
#   SCAIFE_CONTAINER=<viewer> bash scripts/pdf-backlog.sh <label> <out-dir-in-container> <urn-list-file>
#       e.g. SCAIFE_CONTAINER=scaife-viewer-oga bash scripts/pdf-backlog.sh kit-eng1 /sv-data/pdf/oga-low \
#                ~/bench/translate_kit/works/_greek_oga/exported_urns.txt
#       SCAIFE_CONTAINER is the viewer whose image, volumes and environment (so whose corpus set) the builders
#       take: scaife-viewer (the live clones; the default) or scaife-viewer-oga (the OGA set); the kit's refresh
#       passes its own queue's.
#   bash scripts/pdf-backlog.sh --wait      # block until no backlog container runs (at most PDF_BACKLOG_WAIT s, default 14400; exit 1 after that)
#   bash scripts/pdf-backlog.sh --status    # the names of the backlog containers running now
#
# PDF_BACKLOG_CONTAINERS (default 4) containers named pdf-backlog-<n> each run
# `build_pdfs --all-kit --label <label> --exact --urns <list> --update --out <out>`: a book newer than its
# texts and built by the current code is kept, the rest built, the list copied into the volume first as
# `<out>-urns.txt`. The list is the queue's own exported_urns.txt, never one made by hand (the collector
# makes the folder the set it is given). The container's environment is read from the running viewer
# into a file that lives only while the containers start. A launch while backlog containers run adds
# nothing and exits 0 (the builders share the cache's markers and never undo each other's work, but one
# set is enough); the viewer container not running is exit 1; a bad call exit 2.
set -u
C="${SCAIFE_CONTAINER:-scaife-viewer}"
# docker directly when it answers (the docker group, Docker Desktop, rootless), else through `sg docker` (Linux)
if ! command -v sg >/dev/null 2>&1 || id -nG | grep -qw docker || docker info >/dev/null 2>&1; then dk() { docker "$@"; }; else dk() { sg docker -c "$(printf '%q ' docker "$@")"; }; fi
running() { dk ps --format '{{.Names}}' | grep '^pdf-backlog-' || true; }
usage() { echo "usage: $0 <label> <out-dir-in-container> <urn-list-file> | --wait | --status" >&2; exit 2; }
case "${1:-}" in
  --status) running; exit 0 ;;
  --wait)
    start=$(date +%s)
    while [ -n "$(running)" ]; do
      if [ $(( $(date +%s) - start )) -ge "${PDF_BACKLOG_WAIT:-14400}" ]; then echo "$(date '+%F %T') [pdf-backlog] still running after ${PDF_BACKLOG_WAIT:-14400} s: $(running | tr '\n' ' ')" >&2; exit 1; fi
      sleep "${PDF_BACKLOG_POLL:-30}"
    done
    echo "$(date '+%F %T') [pdf-backlog] no backlog container runs"; exit 0 ;;
esac
[ $# -eq 3 ] || usage
LABEL="$1"; OUT="$2"; LIST="$3"
[ -f "$LIST" ] || { echo "no such list: $LIST" >&2; exit 2; }
dk ps --format '{{.Names}}' | grep -qx "$C" || { echo "$(date '+%F %T') [pdf-backlog] the viewer container $C is not running; nothing launched" >&2; exit 1; }
if [ -n "$(running)" ]; then echo "$(date '+%F %T') [pdf-backlog] backlog containers already run ($(running | tr '\n' ' ')); nothing launched"; exit 0; fi
IMG="$(dk inspect -f '{{.Config.Image}}' "$C")"
NET="$(dk inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}' "$C" | head -1)"
ENVF="$(mktemp)"; chmod 600 "$ENVF"
dk inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$C" > "$ENVF"
IN_LIST="$OUT-urns.txt"
dk cp "$LIST" "$C:$IN_LIST" || { rm -f "$ENVF"; echo "$(date '+%F %T') [pdf-backlog] could not copy the list into $C" >&2; exit 1; }
N="${PDF_BACKLOG_CONTAINERS:-4}"
for n in $(seq 1 "$N"); do
  dk run -d --rm --name "pdf-backlog-$n" -u scaife --volumes-from "$C" --network "$NET" --env-file "$ENVF" "$IMG" \
    python manage.py build_pdfs --all-kit --label "$LABEL" --exact --urns "$IN_LIST" --update --out "$OUT" >/dev/null
done
rm -f "$ENVF"
echo "$(date '+%F %T') [pdf-backlog] $N container(s) building $OUT beside $C (label $LABEL, $(grep -c . "$LIST") listed URNs, list $IN_LIST)"
