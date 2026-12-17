# Shared paths and rsync filters for install.sh and sync.sh. Sourced, not executed.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_HOME="$HOME/.agents/skills"
CLAUDE_HOME="$HOME/.claude"

# Never copied in either direction: machine-local state, caches, nested repos, venvs.
# --no-links drops symlinks (skills provided by the OS or other tools, e.g. omarchy).
RSYNC_SKILLS=(-a --no-links --delete
  --exclude=/synced --exclude=/.trash --exclude=.venv --exclude=.git
  --exclude=__pycache__ --exclude='*.pyc'
  --exclude=/.sources --exclude=/skill-orchestrator/index.tsv)
RSYNC_DIRS=(-a --delete --exclude=__pycache__ --exclude='*.pyc')

# Subdirectories of ~/.claude that belong to this setup.
CLAUDE_DIRS=(hooks)
# Only these subagents are development tools; the rest of ~/.claude/agents is security tooling.
CLAUDE_AGENTS=(Explore.md)

require() { command -v "$1" >/dev/null || { echo "missing dependency: $1" >&2; exit 1; }; }

# Prints the skill names to leave out, one per line.
excluded_skills() { grep -vE '^\s*(#|$)' "$REPO/exclude-skills.txt"; }
