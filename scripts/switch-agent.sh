#!/bin/bash
# The host side of the viewer's corpus-set toggle (README "Corpus sets"). The viewer's /corpora/ page
# writes a request into sv-data/switch/request ("<set> <serial>"); this agent, which bootstrap.sh starts
# on the host (the viewer container cannot run docker), picks it up, runs `scripts/switch-corpora.sh <set>`
# (the front door moves to that set's viewer in about a second; both sets' viewers run all the time, so a
# translation queue is never disturbed), and writes what happened into sv-data/switch/status (key=value
# lines: state, set, serial, message, time), which the page polls. It touches sv-data/switch/heartbeat
# every poll, so the page can tell when no agent runs. A status left at "switching" by an agent that stopped
# while a switch ran is reported as failed when the next agent starts, so the page never waits on it for ever.
#
#   bash scripts/switch-agent.sh          # loop for ever; exits 0 at once if one already runs (agent.pid)
#   bash scripts/switch-agent.sh --once   # handle the pending request, if any, and exit (the tests)
#
# SWITCH_DIR         the shared folder (default sv-data/switch under the repository)
# SWITCH_CMD         the switch command (default "bash scripts/switch-corpora.sh"; the tests give a stub)
# SWITCH_AGENT_POLL  seconds between polls (default 5)
set -u
cd "$(dirname "$0")/.."
DIR="${SWITCH_DIR:-sv-data/switch}"
CMD="${SWITCH_CMD:-bash scripts/switch-corpora.sh}"
POLL="${SWITCH_AGENT_POLL:-5}"
mkdir -p "$DIR"

write_status() {   # state set serial message
  printf 'state=%s\nset=%s\nserial=%s\nmessage=%s\ntime=%s\n' "$1" "$2" "$3" "$4" "$(date '+%F %T')" > "$DIR/status.tmp" && mv -f "$DIR/status.tmp" "$DIR/status"
  echo "$(date '+%F %T') [switch-agent] $1 ($2 #$3): $4"
}

handle() {
  [ -s "$DIR/request" ] || return 0
  local set serial last
  read -r set serial < "$DIR/request"
  case "$serial" in ''|*[!0-9]*) return 0 ;; esac
  last=$(cat "$DIR/handled" 2>/dev/null); case "$last" in ''|*[!0-9]*) last=0 ;; esac
  [ "$serial" -gt "$last" ] || return 0
  echo "$serial" > "$DIR/handled"
  case "$set" in clones|oga) ;; *) write_status failed "$set" "$serial" "no such corpus set: $set"; return 0 ;; esac
  write_status switching "$set" "$serial" "moving the front door to the $set set"
  if $CMD "$set"; then write_status served "$set" "$serial" "the viewer serves the $set set"
  else write_status failed "$set" "$serial" "the switch to $set failed: its viewer is not running or did not answer; see sv-data/logs/switch-agent.log"; fi
}

recover() {   # a switch the last agent did not finish
  [ -s "$DIR/status" ] || return 0
  local state set serial
  state=$(sed -n 's/^state=//p' "$DIR/status"); set=$(sed -n 's/^set=//p' "$DIR/status"); serial=$(sed -n 's/^serial=//p' "$DIR/status")
  [ "$state" = switching ] || return 0
  write_status failed "$set" "$serial" "the switch to $set was interrupted (the agent stopped while it ran); ask again"
}

if [ "${1:-}" = "--once" ]; then touch "$DIR/heartbeat"; recover; handle; exit 0; fi
# one agent per folder: a pid file whose process is a switch agent (not a pid a reboot gave to something else)
if [ -s "$DIR/agent.pid" ] && [ "$(cat "$DIR/agent.pid")" != "$$" ] && ps -o args= -p "$(cat "$DIR/agent.pid")" 2>/dev/null | grep -q switch-agent; then
  echo "$(date '+%F %T') [switch-agent] already running (pid $(cat "$DIR/agent.pid"))"; exit 0
fi
recover
echo "$$" > "$DIR/agent.pid"
[ -s "$DIR/status" ] || write_status idle "" 0 "no request yet"
echo "$(date '+%F %T') [switch-agent] watching $DIR every ${POLL}s (pid $$)"
while :; do touch "$DIR/heartbeat"; handle; sleep "$POLL"; done
