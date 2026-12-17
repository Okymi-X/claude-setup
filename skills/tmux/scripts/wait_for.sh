#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 <session> <regex> <timeout_seconds>" >&2
  echo "Polls the pane every 0.5s until <regex> (extended regex) appears." >&2
  echo "Prints the last 5 matching lines and exits 0 on match." >&2
  echo "Exits 1 on timeout, 2 if tmux missing, 3 if session doesn't exist." >&2
  exit 1
}

[ $# -eq 3 ] || usage

command -v tmux >/dev/null 2>&1 || {
  echo "ERROR: tmux is not installed." >&2
  exit 2
}

session="$1"
regex="$2"
timeout="$3"

tmux has-session -t "$session" 2>/dev/null || {
  echo "ERROR: no such session: $session" >&2
  exit 3
}

start=$(date +%s)
interval=0.5

while true; do
  output=$(tmux capture-pane -p -t "$session" -S -200)
  if echo "$output" | grep -qE "$regex"; then
    echo "$output" | tail -5
    exit 0
  fi
  now=$(date +%s)
  elapsed=$(( now - start ))
  if [ "$elapsed" -ge "$timeout" ]; then
    echo "ERROR: timed out after ${timeout}s waiting for pattern: $regex" >&2
    exit 1
  fi
  sleep "$interval"
done
