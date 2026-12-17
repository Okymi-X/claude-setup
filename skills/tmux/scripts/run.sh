#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 <session> <command...>" >&2
  echo "Creates the tmux session (200x50, detached) if it doesn't exist," >&2
  echo "sends <command>, and prints the last 40 lines of the pane." >&2
  exit 1
}

[ $# -ge 2 ] || usage

command -v tmux >/dev/null 2>&1 || {
  echo "ERROR: tmux is not installed. Install it: apt install tmux | brew install tmux | apk add tmux" >&2
  exit 2
}

session="$1"
shift
cmd="$*"

if ! tmux has-session -t "$session" 2>/dev/null; then
  tmux new-session -d -s "$session" -x 200 -y 50
fi

tmux send-keys -t "$session" -l "$cmd"
tmux send-keys -t "$session" Enter

sleep 0.3
tmux capture-pane -p -t "$session" -S -40
