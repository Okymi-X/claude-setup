#!/usr/bin/env bash
# Repo -> machine. Installs skills, rules, hooks and settings for Claude Code.
# Existing files are backed up to ~/.claude/backups/setup-<timestamp> before being replaced.
# Usage: ./install.sh [--dry-run] [--no-venv]
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
require rsync; require jq; require python3

dry=0; venv=1
for a in "$@"; do case "$a" in
  --dry-run) dry=1 ;; --no-venv) venv=0 ;;
  -h|--help) sed -n '2,4p' "$0"; exit 0 ;;
  *) echo "unknown option: $a" >&2; exit 2 ;; esac; done

run() { if [ "$dry" = 1 ]; then echo "[dry-run] $*"; else "$@"; fi; }
stamp=$(date +%Y%m%d-%H%M%S); backup="$CLAUDE_HOME/backups/setup-$stamp"
save() { [ -e "$1" ] && run mkdir -p "$backup" && run cp -a "$1" "$backup/$(echo "$1" | tr / _)"; true; }

# 1. Skills: canonical store in ~/.agents/skills, merged (nothing outside the repo set is deleted).
run mkdir -p "$SKILLS_HOME" "$CLAUDE_HOME/skills"
run rsync -a --exclude=/.disabled-in-claude.txt "$REPO/skills/" "$SKILLS_HOME/"
run cp "$REPO/skills/.disabled-in-claude.txt" "$SKILLS_HOME/.disabled-in-claude.txt"

# 2. Enable every skill for Claude except those listed as disabled (token saving).
enabled=0
for dir in "$REPO"/skills/*/; do
  n=$(basename "$dir")
  grep -qxF "$n" "$REPO/skills/.disabled-in-claude.txt" && continue
  link="$CLAUDE_HOME/skills/$n"
  [ -e "$link" ] || [ -L "$link" ] || { run ln -s "$SKILLS_HOME/$n" "$link"; enabled=$((enabled+1)); }
done
echo "skills: $(ls "$REPO/skills" | wc -l) installed, $enabled newly enabled"

# 3. Rules, agents, hooks.
save "$CLAUDE_HOME/CLAUDE.md"; run cp "$REPO/claude/CLAUDE.md" "$CLAUDE_HOME/CLAUDE.md"
save "$HOME/AGENTS.md";        run cp "$REPO/home/AGENTS.md" "$HOME/AGENTS.md"
run mkdir -p "$CLAUDE_HOME/agents" "$CLAUDE_HOME/hooks"
run cp "$REPO"/claude/agents/*.md "$CLAUDE_HOME/agents/"
run rsync -a "$REPO/claude/hooks/" "$CLAUDE_HOME/hooks/"

# 4. Settings: repo keys win, machine-only keys (plugins, theme, model) are kept.
settings="$CLAUDE_HOME/settings.json"; save "$settings"
if [ "$dry" = 0 ]; then
  [ -f "$settings" ] || echo '{}' > "$settings"
  jq -s '.[0] * .[1]' "$settings" "$REPO/claude/settings.json" > "$settings.tmp" && mv "$settings.tmp" "$settings"
fi

# 5. teamflow CLI on PATH, then its optional parser backend.
run mkdir -p "$HOME/.local/bin"; run install -m 755 "$REPO/bin/teamflow" "$HOME/.local/bin/teamflow"
[ "$venv" = 1 ] && run sh "$SKILLS_HOME/team-git-workflow/scripts/install.sh" || true

# 6. Rebuild the skill router index for this machine.
run python3 "$SKILLS_HOME/skill-orchestrator/scripts/build_index.py"
echo "done. Restart Claude Code. Backups (if any): $backup"
