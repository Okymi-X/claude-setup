# Architecture

## Overview
`teamflow` is a local CLI that runs a branch-per-task Git workflow, enforces the docs/ contract and a quality gate on task branches, and keeps a private code index plus shared project memory so agents resume work across sessions.

## Components
- `scripts/teamflow.py`: CLI entry point, argument parsing and dispatch only.
- `tflib/gitutil.py`: every Git fact (root, branches, status, diffs).
- `tflib/workflow.py`: init, status, start, finish (local merges, never push).
- `tflib/docscheck.py`, `tflib/tasks.py`, `tflib/report.py`: docs contract, TASKS.md model, findings with per-task allowances.
- `tflib/standards.py`: quality gate over lines added by a branch (secrets, debug, risky, duplication, SRP, commits).
- `tflib/design.py`: design and accessibility rules for UI files (slop patterns, copy, tokens, WCAG contrast, focus, tap targets).
- `tflib/extract.py`: symbols, imports, summaries, clone windows per file; Python via `ast`.
- `tflib/treesitter.py`: exact symbols for 18 other languages through cached tree-sitter grammars (tags queries); returns None so `extract.py` falls back to patterns.
- `tflib/index.py`, `tflib/query.py`: SQLite index and read commands (map, sym, show, find, refs, deps).
- `tflib/semantic.py`: semantic near-duplicate warnings; vecgrep runs under `unshare -rn` on a private mirror (one redacted file per function) in `<git-dir>/teamflow/semantic`, pinned there by a `.vecgrep` marker so the repository is never written; warmed in the background by the SessionStart hook.
- `tflib/memory.py`, `tflib/context.py`: docs/MEMORY.md writes and lint, session-start brief.
- `tflib/security.py`, `tflib/config.py`: secrets, redaction, sensitive paths, private storage; thresholds read from main.

## Data flow
Working tree -> `git ls-files` -> extract (per file) -> `<git-dir>/teamflow/index.sqlite` -> queries and gate. Gate input is `git diff main...HEAD`; results go to stdout and the exit code. Memory flows only through `docs/MEMORY.md`.

## Interfaces
CLI subcommands documented in `scripts/teamflow.py`; Claude Code SessionStart hook runs `context --hook`; wrapper `~/.local/bin/teamflow`.

## Dependencies
Python 3.11+ standard library (sqlite3 with FTS5, tomllib). Optional: `.venv` with tree-sitter-language-pack for exact parsing, `gitleaks`, `vecgrep`. Every optional dependency has a fallback.

## Deployment
Installed in place under `~/.agents/skills/team-git-workflow`; `scripts/install.sh` creates `.venv` (pinned tree-sitter-language-pack), downloads grammars once and checks they load offline. `teamflow.py` re-executes itself with `.venv/bin/python` when present (`TEAMFLOW_NO_VENV=1` disables it).

## Tradeoffs
- Index is a disposable cache (schema mismatch -> rebuild) to keep migrations out of the code.
- Contentless FTS keeps code out of the index at the cost of reading snippets live.
- Regex extraction fallback trades precision for zero dependencies.
