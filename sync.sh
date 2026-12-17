#!/usr/bin/env bash
# Machine -> repo. Refreshes this repository from the live setup, development content only.
# Settings are reduced to portable keys: account, plugin, theme and personal-repo entries are dropped.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
require rsync; require jq

excludes=(); while read -r n; do excludes+=(--exclude="/$n"); done < <(excluded_skills)
rsync "${RSYNC_SKILLS[@]}" "${excludes[@]}" "$SKILLS_HOME/" "$REPO/skills/"

mkdir -p "$REPO/claude/agents"
for a in "${CLAUDE_AGENTS[@]}"; do cp "$CLAUDE_HOME/agents/$a" "$REPO/claude/agents/$a"; done
for d in "${CLAUDE_DIRS[@]}"; do rsync "${RSYNC_DIRS[@]}" "$CLAUDE_HOME/$d/" "$REPO/claude/$d/"; done

# Hooks must not hardcode this machine's home directory.
grep -rlE '/home/[a-z]+' "$REPO/claude/hooks" | xargs -r sed -i -E 's#/home/[a-z]+#$HOME#g'

# Keep the router and the disabled list consistent with the filtered skill set.
sed -i -E '/pentest|Bug bounty|Red-team ops|Reports \(security\)/d' "$REPO/skills/skill-orchestrator/SKILL.md"
grep -vxFf <(excluded_skills) "$SKILLS_HOME/.disabled-in-claude.txt" > "$REPO/skills/.disabled-in-claude.txt" || true

# Rule files: drop the offensive-security section, keep everything else verbatim.
strip_security() { awk '/^# Authorized security work/{skip=1;next} /^# /{skip=0} !skip' "$1"; }
strip_security "$CLAUDE_HOME/CLAUDE.md" > "$REPO/claude/CLAUDE.md"
strip_security "$HOME/AGENTS.md"        > "$REPO/home/AGENTS.md"

jq 'del(.enabledPlugins, .autoMode, .theme, .model)
    | .permissions.allow |= map(select(test("burp|sysreptor|reptor|expressvpn|higgsfield") | not))
    | walk(if type == "string" then gsub("/home/[^/\"]+"; "$HOME") else . end)' \
  "$CLAUDE_HOME/settings.json" > "$REPO/claude/settings.json"

# Fail loudly rather than publish a credential (documented placeholders are ignored).
if grep -rIhE '(ghp_[A-Za-z0-9]{36}|sk-ant-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[0-9]{6,})' \
     --exclude-dir=.git "$REPO" | grep -qvE 'FAKE|EXAMPLE|AAAAAAAA|aaaaaaaa|ABCDEFGH'; then
  echo "possible secret found in repo, review before committing" >&2; exit 1
fi
if command -v gitleaks >/dev/null; then
  gitleaks dir "$REPO" --config "$REPO/.gitleaks.toml" --no-banner --redact >/dev/null \
    || { echo "gitleaks reported findings" >&2; exit 1; }
fi
echo "synced: $(find "$REPO/skills" -maxdepth 1 -mindepth 1 -type d | wc -l) skills"
