#!/bin/bash
# Bring the viewer stack up, or back after it was stopped (README "Stopping / restarting"):
# `bash scripts/start-stack.sh [clones|oga]` runs bootstrap.sh detached (its `compose up` stays attached for
# ever, so it is left running in the background with its log under sv-data/logs/), with the set named as the
# one the front door serves at start (SCAIFE_CORPORA; without one the set served last, or the clones), waits
# until the front door answers on http://localhost:$SCAIFE_VIEWER_PORT (8000; SCAIFE_URL names another) and
# every set's viewer answers too (sv-data/switch/available; the OGA viewer starts once the clones viewer is
# healthy, so it comes later), and exits 0: a switch to either set works from then on. Exits 1 if that takes
# longer than START_TIMEOUT seconds (default 14400: a first boot indexes each set in turn) or the bootstrap
# reports an error. Nothing is killed: the compose
# clients of earlier bootstraps stay (README, "Rebuilding"). PDF backlog containers (scripts/pdf-backlog.sh)
# are waited for first, at most START_BACKLOG_TIMEOUT seconds (default 14400): a bootstrap recreates the
# containers whose volumes their builds use. SCAIFE_DATA_SOURCES names the corpora as for bootstrap.sh.
# Switching the set the front door serves needs no restart: scripts/switch-corpora.sh does it in a second.
set -u
SET="${1:-}"
case "$SET" in clones|oga|"") ;; *) echo "usage: $0 [clones|oga]" >&2; exit 2 ;; esac
cd "$(dirname "$0")/.."
mkdir -p sv-data/logs
LOG="sv-data/logs/bootstrap-$(date +%Y%m%d-%H%M%S).log"
URL="${SCAIFE_URL:-http://localhost:${SCAIFE_VIEWER_PORT:-8000}}"
TIMEOUT="${START_TIMEOUT:-14400}"
if [ -n "$(bash scripts/pdf-backlog.sh --status)" ]; then      # a bootstrap recreates the containers the backlog's builds share volumes with
  echo "$(date '+%F %T') [start-stack] PDF backlog containers run ($(bash scripts/pdf-backlog.sh --status | tr '\n' ' ')); waiting for them before the start"
  PDF_BACKLOG_WAIT="${START_BACKLOG_TIMEOUT:-14400}" bash scripts/pdf-backlog.sh --wait || exit 1
fi
echo "$(date '+%F %T') [start-stack] bootstrapping${SET:+ with the front door on the $SET set} with data sources ${SCAIFE_DATA_SOURCES:-$(pwd)/data-sources}; waiting for $URL, at most $TIMEOUT s; log $LOG"
if [ -n "${START_DRY_RUN:-}" ]; then echo "dry run: SCAIFE_CORPORA=$SET SCAIFE_DATA_SOURCES=${SCAIFE_DATA_SOURCES:-} bash bootstrap.sh"; exit 0; fi
DOCKER_CMD="bash bootstrap.sh"
if command -v setsid >/dev/null 2>&1; then DETACH="setsid nohup"; else DETACH="nohup"; fi    # macOS has no setsid
# docker directly when it answers (the docker group, Docker Desktop, rootless), else through `sg docker` (Linux)
if ! command -v sg >/dev/null 2>&1 || id -nG | grep -qw docker || docker info >/dev/null 2>&1; then $DETACH env SCAIFE_CORPORA="$SET" bash bootstrap.sh > "$LOG" 2>&1 &
else $DETACH env SCAIFE_CORPORA="$SET" sg docker -c "$DOCKER_CMD" > "$LOG" 2>&1 &
fi
start=$(date +%s)
# compose says "Started" for a container it (re)created and "Running" for one it left as it was
until grep -q "Container scaife-front *\(Started\|Running\)" "$LOG" 2>/dev/null && [ "$(curl -s -o /dev/null -w '%{http_code}' "$URL/")" = "200" ]; do
  if [ $(( $(date +%s) - start )) -ge "$TIMEOUT" ]; then echo "$(date '+%F %T') [start-stack] the front door did not come up within $TIMEOUT s; see $LOG" >&2; exit 1; fi
  # bootstrap.sh's own errors start "ERROR:", compose's "Error" (container output is prefixed with the container's name)
  if grep -qE "^(ERROR|Error)" "$LOG" 2>/dev/null; then echo "$(date '+%F %T') [start-stack] bootstrap failed; see $LOG" >&2; grep -E "^(ERROR|Error)" "$LOG" | head -3 >&2; exit 1; fi
  sleep 15
done
echo "$(date '+%F %T') [start-stack] the front door answers; it serves the $(cat sv-data/switch/served 2>/dev/null || echo unknown) set"
if ! command -v sg >/dev/null 2>&1 || id -nG | grep -qw docker || docker info >/dev/null 2>&1; then dk() { docker "$@"; }; else dk() { sg docker -c "$(printf '%q ' docker "$@")"; }; fi
for set in $(cat sv-data/switch/available 2>/dev/null); do        # the other set's viewer may still be starting
  if [ "$set" = clones ]; then c=scaife-viewer; else c="scaife-viewer-$set"; fi
  until dk exec "$c" curl -fs -o /dev/null http://localhost:8000/ 2>/dev/null; do
    if [ $(( $(date +%s) - start )) -ge "$TIMEOUT" ]; then echo "$(date '+%F %T') [start-stack] the $set set's viewer ($c) did not answer within $TIMEOUT s; see $LOG" >&2; exit 1; fi
    sleep 15
  done
  echo "$(date '+%F %T') [start-stack] the $set set's viewer ($c) answers"
done
