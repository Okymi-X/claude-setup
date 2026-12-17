# Memory

## Current state
- Repo complete and installable. Next: add a git remote and push when the user asks.

## Decisions
- 2026-12-17 T-001: Export only development skills; security and red-team skills are listed in `exclude-skills.txt` and filtered in `sync.sh`.
- 2026-12-17 T-001: settings.json drops plugins, theme, model and autoMode so it stays portable; installer merges it over the local file.
- 2026-12-17 T-002: README is `README.md` at the user's explicit request; fixtures with fake keys are allowlisted in `.gitleaks.toml` by path.

## Pitfalls

## Commands
- Refresh from machine: `./sync.sh`; install: `./install.sh --dry-run` then `./install.sh`.
