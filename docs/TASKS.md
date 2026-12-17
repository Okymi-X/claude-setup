# Tasks

Format: team-git-workflow references/docs-contract.md. One task = one branch = one merge.

## T-001 Export and install the development Claude setup
- Status: done
- Type: feat
- Branch: -
- Depends: -
- Acceptance: sync.sh exports only development skills, rules, hooks and portable settings; install.sh installs them into an empty HOME with the skills enabled and the router index rebuilt.
- Verification: HOME=$(mktemp -d) ./install.sh --no-venv -> "214 installed, 178 newly enabled", 178 links in .claude/skills, 0 hunt/pentest skills, SessionStart hook present (2026-12-17)

## T-002 Secret audit and Claude-driven install README
- Status: done
- Type: docs
- Branch: -
- Depends: T-001
- Acceptance: gitleaks reports no leaks on the tree and history; the hook has no hardcoded home path; README.md documents install by asking Claude and by hand.
- Verification: gitleaks dir . --config .gitleaks.toml -> no leaks found; gitleaks git . --config .gitleaks.toml -> no leaks found; ./sync.sh -> synced: 214 skills (2026-12-17)
