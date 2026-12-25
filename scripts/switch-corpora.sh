#!/bin/bash
# Switch the corpus set the front door serves (README "Corpus sets"): `bash scripts/switch-corpora.sh clones|oga`.
# Both sets' viewers run all the time (scaife-viewer, the live clones, on port 8001; scaife-viewer-oga, the OGA
# snapshot, on 8002), and port 8000 is nginx (scaife-front), which forwards to the viewer named in
# sv-data/switch/served.conf. This script checks that the set's viewer runs and answers, rewrites that file,
# writes the set's name into sv-data/switch/served, counts the switch in sv-data/switch/generation (the viewer
# adds it to the library's api_version, so a browser drops its cached library list), has nginx test the new
# file and reload, and waits until the front door reports the set (the `served` field of its /corpora/status/
# JSON), at most SWITCH_TIMEOUT seconds (default 60). Nothing is rebuilt or restarted, so a switch takes about a
# second and never disturbs the translate_kit's queues, whose refreshes talk to their own set's container. Exit 0
# when the set is served; 1 when its viewer or the front door is not running, nginx refuses the file, or the door
# did not follow (then served.conf and served are put back as they were and nginx reloaded again, so the record
# always names the set the door serves; only the generation stays counted); 2 for a bad call. The kit's hand-over
# runs it between two queues (HANDOVER_BEFORE in scripts/queue_handover.sh); the viewer's Corpus set page runs it
# through scripts/switch-agent.sh. SWITCH_DIR (default sv-data/switch), SCAIFE_URL (default
# http://localhost:$SCAIFE_VIEWER_PORT, 8000) and SWITCH_FRONT (default scaife-front) can be set;
# scripts/start-stack.sh brings the stack up or back.
set -u
SET="${1:-}"
case "$SET" in clones|oga) ;; *) echo "usage: $0 clones|oga" >&2; exit 2 ;; esac
cd "$(dirname "$0")/.."
DIR="${SWITCH_DIR:-sv-data/switch}"
URL="${SCAIFE_URL:-http://localhost:${SCAIFE_VIEWER_PORT:-8000}}"
FRONT="${SWITCH_FRONT:-scaife-front}"
TIMEOUT="${SWITCH_TIMEOUT:-60}"
if [ "$SET" = clones ]; then C="scaife-viewer"; else C="scaife-viewer-$SET"; fi
# docker directly when it answers (the docker group, Docker Desktop, rootless), else through `sg docker` (Linux)
if ! command -v sg >/dev/null 2>&1 || id -nG | grep -qw docker || docker info >/dev/null 2>&1; then dk() { docker "$@"; }; else dk() { sg docker -c "$(printf '%q ' docker "$@")"; }; fi
say() { echo "$(date '+%F %T') [switch-corpora] $*"; }
running="$(dk ps --format '{{.Names}}')"
if ! grep -qx "$C" <<< "$running"; then
  say "the $SET set's viewer ($C) is not running; nothing switched (sets available: $(cat "$DIR/available" 2>/dev/null || echo unknown))" >&2; exit 1
fi
if ! grep -qx "$FRONT" <<< "$running"; then say "the front door ($FRONT) is not running; nothing switched" >&2; exit 1; fi
if ! dk exec "$C" curl -fs -o /dev/null http://localhost:8000/; then say "the $SET set's viewer ($C) does not answer yet; nothing switched" >&2; exit 1; fi
mkdir -p "$DIR"
# The record follows the door: served.conf and served are put back as they were whenever nginx refuses the new
# file or the door does not follow (`nginx -s reload` itself only sends the signal, so the file is tested first).
prev_conf=""; [ -f "$DIR/served.conf" ] && prev_conf="$(cat "$DIR/served.conf")"
prev_set=""; [ -f "$DIR/served" ] && prev_set="$(cat "$DIR/served")"
restore() {
  if [ -n "$prev_conf" ]; then printf '%s\n' "$prev_conf" > "$DIR/served.conf.tmp" && mv -f "$DIR/served.conf.tmp" "$DIR/served.conf"; else rm -f "$DIR/served.conf"; fi
  if [ -n "$prev_set" ]; then echo "$prev_set" > "$DIR/served"; else rm -f "$DIR/served"; fi
}
printf 'set $served %s;\n' "$C:8000" > "$DIR/served.conf.tmp" && mv -f "$DIR/served.conf.tmp" "$DIR/served.conf"
if ! dk exec "$FRONT" nginx -t >/dev/null 2>&1; then
  restore; say "nginx refuses the new front-door file (docker exec $FRONT nginx -t); the front door still serves the set it did" >&2; exit 1
fi
if ! dk exec "$FRONT" nginx -s reload; then
  restore; say "nginx did not reload (docker logs $FRONT); the front door still serves the set it did" >&2; exit 1
fi
echo "$SET" > "$DIR/served"
gen=$(cat "$DIR/generation" 2>/dev/null); case "$gen" in ''|*[!0-9]*) gen=0 ;; esac
echo $((gen + 1)) > "$DIR/generation"
served_now() { curl -s --max-time 10 "$URL/corpora/status/" | grep -o '"served": *"[a-z]*"' | sed 's/.*"\([a-z]*\)"$/\1/'; }
start=$(date +%s)
until [ "$(served_now)" = "$SET" ]; do
  if [ $(( $(date +%s) - start )) -ge "$TIMEOUT" ]; then
    restore; dk exec "$FRONT" nginx -s reload >/dev/null 2>&1
    say "the front door did not report the $SET set within $TIMEOUT s; it is back on the set it served (${prev_set:-none recorded})" >&2; exit 1
  fi
  sleep 1
done
say "the front door serves the $SET set (switch $((gen + 1)))"
