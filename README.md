# claude-setup

A development-focused Claude Code setup in one repo: 214 skills, global rules, a session hook, workflow tooling, and an installer. It contains no credentials and no security or red-team content.

## Install by asking Claude

Open Claude Code in any directory and paste:

```text
Install my Claude setup. Clone https://github.com/Okymi-X/claude-setup into ~/Projects/claude-setup
(or pull it if it exists), run ./install.sh --dry-run and show me the summary, then run
./install.sh. Do not edit any file in the repo. Afterwards tell me what was backed up and
to restart Claude Code.
```

Claude clones, previews, installs, and reports. Restart Claude Code once it finishes so the new skills and rules load.

## Install by hand

```bash
git clone https://github.com/Okymi-X/claude-setup ~/Projects/claude-setup
cd ~/Projects/claude-setup
./install.sh --dry-run   # preview, changes nothing
./install.sh             # install
```

Requires `bash`, `rsync`, `jq`, `python3`. Options: `--dry-run`, `--no-venv` (skip the optional tree-sitter parser download used by `teamflow`).

## What gets installed

| Where | What |
|---|---|
| `~/.agents/skills/` | All skills (the canonical store) |
| `~/.claude/skills/` | One symlink per skill, except those in `skills/.disabled-in-claude.txt` (kept off to save tokens, still reachable through `skill-orchestrator`) |
| `~/.claude/CLAUDE.md`, `~/AGENTS.md` | Global rules: delivery standard, verification, docs contract, git attribution |
| `~/.claude/settings.json` | Merged: `SessionStart` hook plus permissions and per-model settings from this repo |
| `~/.claude/hooks/` | `guard-new-markdown.sh`, blocks stray Markdown files |
| `~/.claude/agents/` | `Explore` subagent |
| `~/.local/bin/teamflow` | CLI for task branches, project memory and code maps |

Existing `CLAUDE.md`, `AGENTS.md` and `settings.json` are copied to `~/.claude/backups/setup-<timestamp>/` before being replaced. Settings are merged, so your plugins, theme and model choice survive. Skills already present are updated, and nothing else is deleted.

## What the setup does

- **Workflow skills**: `project-workflow`, `developer-discipline`, `team-git-workflow` (one task, one branch, one gated merge) and `project-memory` keep every project on a `docs/TASKS.md` and `docs/MEMORY.md` contract.
- **Routing**: `skill-orchestrator` indexes every skill, including disabled ones, so Claude picks the right one.
- **Engineering**: architecture, backend, frontend, fullstack, QA, DevOps, Cloudflare, databases, CI/CD, code review, TDD.
- **Design**: UI, typography, motion, landing pages, design systems, accessibility.

## Keep it in sync

After you change your local setup:

```bash
./sync.sh
git add -A && git commit -m "chore: refresh setup"
```

`sync.sh` copies only development content, strips machine-specific settings, rewrites home paths to `$HOME`, and runs a secret scan.

## Security

- `exclude-skills.txt` lists skills that are never exported (security, offensive and bug-bounty tooling). Edit it, then run `./sync.sh`, to change what ships.
- Credentials, history, plugins, theme and `autoMode` are never exported.
- `sync.sh` fails if it finds a credential pattern, and runs `gitleaks` when installed, using `.gitleaks.toml`. That file allowlists only the fake keys that skills ship as test fixtures and examples. Run `gitleaks dir . --config .gitleaks.toml` yourself at any time.

## Layout

```text
install.sh  sync.sh  lib.sh  exclude-skills.txt  .gitleaks.toml
skills/     development skills
claude/     CLAUDE.md, settings.json, hooks, agents
home/       AGENTS.md
bin/        teamflow
docs/       TASKS.md, MEMORY.md (project contract)
```
