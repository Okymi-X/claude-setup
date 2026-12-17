#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 <session> [lines]" >&2
  echo "Prints the last <lines> (default 50) lines of the session's pane as plain text." >&2
  exit 1
}

[ $# -ge 1 ] || usage

command -v tmux >/dev/null 2>&1 || {
  echo "ERROR: tmux is not installed." >&2
  exit 2
}

session="$1"
lines="${2:-50}"

tmux has-session -t "$session" 2>/dev/null || {
  echo "ERROR: no such session: $session" >&2
  exit 3
}

tmux capture-pane -p -t "$session" -S "-$lines"
