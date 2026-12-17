# Rules

## Engineering
- Core runs on the Python standard library; optional dependencies must degrade to a working fallback.
- One responsibility per module; the CLI only parses and dispatches.

## Security
- No network access at runtime. Grammar downloads happen only in `scripts/install.sh`; runtime loads grammars cache-only.
- Index storage stays inside the git directory, 0700/0600, never follows symlinks; sensitive files are never indexed or printed.
- All SQL is parameterized; user search input is quoted before FTS5.

## Testing
- `python3 -m unittest discover -s tests` must pass, with and without the optional `.venv`.

## Style
- No emoji, no AI attribution in commits, the gate's own thresholds apply to this code.

## Operations
- Gate thresholds are read from `.teamflow.toml` on main only.
- The SessionStart hook must stay silent outside opted-in repositories and must never fail a session.
