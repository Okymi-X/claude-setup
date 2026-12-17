# docs/ contract

Binding for every agent (Claude, Codex, Gemini, others) working in a project that uses `project-workflow`. Enforced by `teamflow.py check`. If an existing project already has equivalent documents, keep them and link them from the canonical file instead of duplicating.

## Allowed documentation files

Only these six files may be created under `docs/`: `PRD.md`, `ARCHITECTURE.md`, `RULES.md`, `DESIGN.md`, `TASKS.md`, `MEMORY.md`. Outside `docs/`, an agent may only edit Markdown files that already exist (README, CHANGELOG, AGENTS.md, CLAUDE.md...). Never add plans, notes, reports, summaries, handoffs, `NOTES.md`, `PLAN.md`, `TODO.md`, `docs/plan-*.md`, etc. Those go in `TASKS.md`, `MEMORY.md` or the conversation.

## Which documents exist (tiers)

| Tier | File | Create when |
|---|---|---|
| Required | `TASKS.md` | Always, before the first code change |
| Required | `MEMORY.md` | Always, before the first code change |
| Triggered | `PRD.md` | New project, or a new user-facing feature/product scope |
| Triggered | `ARCHITECTURE.md` | 2+ components/services, persistent storage, network/external APIs, or a non-obvious structure |
| Triggered | `RULES.md` | The project has constraints a newcomer would break (security, style, testing, ops, licensing) |
| Triggered | `DESIGN.md` | User-facing UI, CLI UX, or public API design decisions |

"Triggered" means: when the trigger is true, the document is mandatory, not optional. When it is false, do not create an empty shell.

## When to update (per merged task)

- `TASKS.md`: every task, always (status, branch, verification).
- `MEMORY.md`: a decision was made, a pitfall was found, a command/setup step was learned, or handoff state changed.
- `ARCHITECTURE.md`: a component, boundary, data flow, dependency or deployment shape changed.
- `RULES.md`: a new constraint was agreed or discovered.
- `DESIGN.md`: a user workflow, state, or API/UI contract changed.
- `PRD.md`: scope, requirement or acceptance criteria changed (only with the user's agreement).

A branch that changes code but no file in `docs/` fails `check --task`.

## TASKS.md format (machine-checked)

```markdown
# Tasks

## T-001 Short imperative title
- Status: todo
- Type: feat
- Branch: -
- Depends: -
- Acceptance: observable result that proves the task is done
- Verification: -
```

Rules:
- Heading: `## T-<3+ digits> <title>`. IDs are unique, sequential, never reused or renumbered.
- `Status`: one of `todo`, `doing`, `review`, `done`, `blocked`, `dropped`.
- `Type`: one of `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`.
- `Branch`: `-` until started, then `<type>/T-001-<slug>`.
- `Depends`: `-` or comma-separated task IDs.
- `Acceptance`: required, concrete, testable.
- `Verification`: required to be real for `done` - the exact commands run and their observed result, e.g. ``pytest -q tests/test_auth.py -> 14 passed (2026-12-03)``. Never "tests pass", "verified", "ok", "-", "TBD".
- `blocked` needs `- Blocker: <reason>`. `dropped` needs `- Reason: <why>`.
- Optional gate allowances, one per line: `- Allow: <rule> <path-glob> - <reason>` with rule in `secret, duplication, srp, emoji, design, copy, risky, debug` and a reason of at least 15 characters. Reviewed like code; see team-git-workflow "Quality gate".
- Order in the file: by ID. Do not delete finished tasks; this file is the project's changelog of work.

## MEMORY.md format

```markdown
# Memory

## Current state
What works now, what is in progress, next action. Rewrite this section, do not append logs.

## Decisions
- 2026-12-03 T-004: chose X over Y because Z.

## Pitfalls
- Symptom -> cause -> fix.

## Commands
- Build: `...`
- Test: `...`
- Run: `...`
```

The four headings are required. Write entries with `teamflow mem add decision|pitfall|command "..." --task T-xxx` and `teamflow mem state "..."` (they refuse secrets, emoji and near-duplicates); hand edits must keep the same shape. Put file paths in backticks so stale references are detected. Never store secrets, tokens, credentials, transient logs, or speculation presented as fact.

## Other documents: required headings

- `PRD.md`: Problem, Users, Scope, Non-goals, Requirements, Acceptance criteria, Open questions.
- `ARCHITECTURE.md`: Overview, Components, Data flow, Interfaces, Dependencies, Deployment, Tradeoffs.
- `RULES.md`: Engineering, Security, Testing, Style, Operations (only project-specific rules; never copy global instructions).
- `DESIGN.md`: Workflows, States, Accessibility, Decisions.

A heading may say `Not applicable: <reason>` instead of being removed. The checker reports missing headings in these four as warnings, so established projects can keep their own structure.

## Quality bar

- Grounded in the repository: every claim matches code, config or observed behavior. Do not invent requirements or architecture.
- Concise: a newcomer reads each file in under five minutes.
- Current: stale statements are corrected in the same branch that makes them stale.
