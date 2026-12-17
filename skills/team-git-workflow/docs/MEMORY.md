# Memory

## Current state
- T-001..T-005 merged: parallel index, tree-sitter backend (offline), renamed and semantic duplicates, design/a11y checks.
- Next: none planned; run scripts/install.sh on new machines for the exact parser.

## Decisions
- 2026-12-03 T-001: Index analysis runs in a process pool (up to 8 workers, from 64 files); only the main process writes SQLite
- 2026-12-03 T-002: Non-Python symbols come from tree-sitter tags queries in .venv, loaded cache-only; the index schema id includes the backend so switching backends rebuilds
- 2026-12-03 T-003: Renamed clones: 8-line windows of line shapes (names->I, numbers->0, strings->""), at least 5 distinct shapes, stored as windows kind=1
- 2026-12-03 T-004: Semantic duplicates are warnings only (threshold 0.6: same meaning ~0.68, unrelated ~0.10); cold vecgrep index ~90s per 5k functions is warmed by the SessionStart background job
- 2026-12-03 T-005: Design checks live in design.py: measurable rules gate the merge (contrast, focus, slop, copy); uniqueness is a Reviewer step with design-qa and adversarial-reviewer recorded in Verification
- 2026-12-03 T-006: Semantic duplicate warnings only for cross-file pairs where neither function calls the other; same-module helpers share vocabulary and scored 0.60-0.75 on this codebase

## Pitfalls
- 2026-12-03 T-002: tree-sitter keyword tokens (unnamed nodes like 'if') double-count complexity -> count only named nodes
- 2026-12-03 T-004: vecgrep writes .vecgrep/ and .gitignore at the detected project root -> search a private mirror pinned by a pre-created .vecgrep marker
- 2026-12-03 T-004: capping the semantic corpus before adding the branch's functions silently skipped them -> always include changed paths, cap only the rest
- 2026-12-03 T-006: Adjacent repeated blocks merged into a region overlapping itself and were reported as self-copies -> drop same-file regions that overlap

## Commands
- Test: `python3 -m unittest discover -s tests`
- Install optional parser backend: `scripts/install.sh` (only network step)
