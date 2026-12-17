#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 [prefix]" >&2
  echo "Kills all tmux sessions whose name starts with <prefix> (default 'agent-')." >&2
  exit 1
}

command -v tmux >/dev/null 2>&1 || {
  echo "ERROR: tmux is not installed." >&2
  exit 2
}

prefix="${1:-agent-}"

sessions=$(tmux ls -F '#{session_name}' 2>/dev/null | grep -E "^${prefix}" || true)

if [ -z "$sessions" ]; then
  echo "No sessions found with prefix '$prefix'."
  exit 0
fi

killed=0
while IFS= read -r s; do
  tmux kill-session -t "$s" && killed=$((killed + 1))
done <<< "$sessions"

echo "Killed $killed session(s) with prefix '$prefix'."
