#!/bin/bash
# Stop the viewer stack (README "Stopping / restarting"): `bash scripts/stop-stack.sh` runs `docker compose down`
# with the compose files, the `oga` profile and the variables bootstrap.sh uses, so every container goes, the
# OGA viewer included, and the data volumes (Postgres, OpenSearch) and sv-data stay; `bash scripts/start-stack.sh`
# brings it back. A bare `docker compose down` needs the same variables set by hand, since the override file
# names the host paths through them (an unset one is an error). SCAIFE_DATA_SOURCES, SCAIFE_OGA_CORPORA and
# SCAIFE_AUDIO_SOURCES default as in bootstrap.sh. PDF backlog containers (scripts/pdf-backlog.sh) are waited
# for first, at most STOP_BACKLOG_TIMEOUT seconds (default 14400): their builds read the texts the viewers
# mount. The host's switch agent keeps running; it does nothing until the stack is back. Exit 0 when compose
# is done, its exit code otherwise, 2 for a bad call. STOP_DRY_RUN prints the compose command and stops.
set -u
[ $# -eq 0 ] || { echo "usage: $0" >&2; exit 2; }
cd "$(dirname "$0")/.."
REPO_ROOT="$(pwd)"
DATA_SOURCES="${SCAIFE_DATA_SOURCES:-$REPO_ROOT/data-sources}"
export SCAIFE_REPO_ROOT="$REPO_ROOT" SCAIFE_DATA_SOURCES="$DATA_SOURCES"
export SCAIFE_OGA_CORPORA="${SCAIFE_OGA_CORPORA:-$DATA_SOURCES/oga-corpora}"
export SCAIFE_AUDIO_SOURCES="${SCAIFE_AUDIO_SOURCES:-$DATA_SOURCES/audio}"
export COMPOSE_PROFILES=oga
if [ -n "$(bash scripts/pdf-backlog.sh --status)" ]; then
  echo "$(date '+%F %T') [stop-stack] PDF backlog containers run ($(bash scripts/pdf-backlog.sh --status | tr '\n' ' ')); waiting for them before the stop"
  PDF_BACKLOG_WAIT="${STOP_BACKLOG_TIMEOUT:-14400}" bash scripts/pdf-backlog.sh --wait || exit 1
fi
cd scaife/scaife-viewer-2026-08-10-001
CMD="docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.override.local.yml down"
echo "$(date '+%F %T') [stop-stack] stopping the stack (data sources $DATA_SOURCES, OGA set $SCAIFE_OGA_CORPORA, audio $SCAIFE_AUDIO_SOURCES)"
if [ -n "${STOP_DRY_RUN:-}" ]; then echo "dry run: COMPOSE_PROFILES=$COMPOSE_PROFILES SCAIFE_REPO_ROOT=$SCAIFE_REPO_ROOT SCAIFE_DATA_SOURCES=$SCAIFE_DATA_SOURCES SCAIFE_OGA_CORPORA=$SCAIFE_OGA_CORPORA SCAIFE_AUDIO_SOURCES=$SCAIFE_AUDIO_SOURCES $CMD"; exit 0; fi
# docker directly when it answers (the docker group, Docker Desktop, rootless), else through `sg docker` (Linux)
if ! command -v sg >/dev/null 2>&1 || id -nG | grep -qw docker || docker info >/dev/null 2>&1; then $CMD; else sg docker -c "$CMD"; fi
rc=$?
[ $rc -eq 0 ] && echo "$(date '+%F %T') [stop-stack] the stack is down; bash scripts/start-stack.sh [clones|oga] brings it back"
exit $rc
