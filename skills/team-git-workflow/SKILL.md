---
name: team-git-workflow
description: Work on a Git project like a disciplined engineering team - split the request into traceable tasks in docs/TASKS.md, do each task on its own branch, gate it with checks, docs and review, then merge it into main. Use for every coding change in a Git project, alongside project-workflow and developer-discipline, and whenever the user asks for branch-per-task, team-style or organized delivery.
---

# Team Git Workflow

One accountable engineer playing every team role, with Git as the paper trail: **one task = one branch = one reviewed merge into main**. `docs/` is the team's shared memory and is enforced by a checker, not by goodwill.

Tooling: `teamflow <command>` (wrapper for `python3 ~/.agents/skills/team-git-workflow/scripts/teamflow.py`, run from anywhere inside the repo). Docs contract: `references/docs-contract.md` - read it before creating or editing any file in `docs/`. Context, code reading and memory: the `project-memory` skill (same CLI).

## Authorization and limits

Using this skill authorizes, inside the resolved project repository only:
- creating local task branches, committing on them, and merging them into the local main branch;
- committing the planning update of `docs/TASKS.md` on main.

It never authorizes, unless the user asks in this conversation: `git push`, opening PRs, force-push, rewriting main's history (rebase/amend/reset of merged commits), deleting unmerged branches, `git stash`/`git reset --hard`/`git checkout -- <file>` on changes you did not make, or changing remotes/hooks/global config. No AI attribution in any commit message (no `Co-Authored-By`, no "Generated with").

Skip the branching (but keep the docs rules) when: the directory is not a project repository, the request is read-only (question, review, analysis), or the user says to work directly on the current branch.

## Roles (one agent, explicit hats)

| Role | Owns | Gate it must pass |
|---|---|---|
| Lead | Task breakdown, order, dependencies, IDs in `docs/TASKS.md` | Every requested outcome maps to >= 1 task with acceptance criteria |
| Developer | Branch, code, tests, commits | Smallest complete change; checks pass on the branch |
| Reviewer | `git diff main...HEAD` read as a stranger | Meets every developer-discipline non-negotiable standard (no emoji, unique design without AI gradient slop, no duplication, single responsibility, secure code); no unrelated edits, debug leftovers, secrets or stray files; matches acceptance |
| QA | Running the real checks | Results observed, pasted as evidence in the task |
| Release | Merge into main, post-merge check, branch cleanup | `teamflow finish` succeeds; main is green |

Change hats explicitly. Do not merge your own branch until the Reviewer and QA gates are passed honestly. Use real subagents for roles only when the user asks for them.

## Procedure

### 0. Preflight
1. Resolve the project root (project-workflow). Read the session brief (`teamflow context`, injected automatically in Claude Code) and run `teamflow status`.
2. If the tree has changes you did not make: never commit, stash or discard them. Ask the user whether to (a) commit them as a baseline on main, or (b) work without branching. Untracked files that are not yours: leave them alone.
3. If `docs/TASKS.md` or `docs/MEMORY.md` is missing, run `teamflow init` (add `--with PRD,ARCHITECTURE,...` only for documents the contract's triggers require). Fill them with real content.

### 1. Plan (Lead, on main)
1. Split the request into tasks that are each independently mergeable and verifiable: one behavior, fix, refactor or doc change per task. Typical size: one focused diff a reviewer can read in a few minutes. A one-line fix is still one task.
2. Add them to `docs/TASKS.md` using the exact format of the contract (ID, Status `todo`, Type, Depends, Acceptance, Verification placeholder). IDs are sequential and never reused.
3. Run `teamflow check`, then commit on main: `docs(tasks): plan T-012..T-014 <topic>`.

### 2. Execute each task (Developer), in dependency order
1. `teamflow start T-012 <short-slug> --type feat|fix|refactor|docs|test|chore|perf`. This creates `<type>/T-012-<slug>` from main and marks the task `doing` with its branch.
2. Implement in small commits. Message format: `<type>(<scope>): <imperative summary> [T-012]`. Commit only files you changed for this task (`git add <paths>`, never `git add -A` on a tree with foreign changes).
3. Discover extra work? Do not widen the branch. Add a new task to TASKS.md (status `todo`) and finish the current one first. A blocker: set status `blocked` with the reason, commit, return to main, report it.

### 3. Review and QA (before merge)
1. Run the project's narrowest relevant checks, then broader ones per blast radius.
2. Read `git diff main...HEAD` as the Reviewer against the developer-discipline non-negotiable standards, using `teamflow show`/`refs` to check callers. Then run the automated gate (`teamflow check --task T-012`, see "Quality gate"). Fix findings in new commits; never weaken code or tests to silence the gate.
3. Record what the next session needs: `teamflow mem add decision|pitfall|command ... --task T-012`, and `teamflow mem state ...` when the handoff state changed.
4. Update docs on the branch: task Status `done`, `Verification:` with the exact commands and observed results, plus MEMORY/ARCHITECTURE/RULES/DESIGN/PRD where the change affects them (contract section "When to update").
5. `teamflow check --task T-012` must pass. Commit the docs: `docs: close T-012`.

### 4. Merge (Release)
1. `teamflow finish T-012 --test "<project check command>"`. It verifies the branch, re-runs the check, merges with `--no-ff` into main, re-runs the check on main, undoes its own merge if main goes red, and deletes the merged branch.
2. Merge conflict: the script aborts the merge. On the task branch run `git merge main`, resolve, re-run checks, then `finish` again. Never resolve by discarding the other side's work without reading it.
3. Next task starts from the updated main.

### Parallel work (optional)
Only for tasks with no shared files and no dependency between them: `git worktree add ../<repo>-T-013 -b feat/T-013-x main`. Merge them one at a time: remove the task worktree, `git switch <task-branch>` in the main worktree, then `finish`. Default is sequential.

### Remote collaboration (only when the user asks)
Push the task branch and open a PR instead of the local merge; put the task's Acceptance and Verification in the PR body. Wait for the user before merging remotely.

## Quality gate (`teamflow check --task`, also run by `finish`)

Checks every line the branch adds, plus the code those lines belong to:

| Rule | Error when | Allow rule |
|---|---|---|
| emoji | any emoji in code, docs, UI copy; any in commit messages | `emoji` |
| secret | vendor key formats, quoted credential literals, gitleaks findings (placeholders, env/config references and test files are warnings) | `secret` |
| debug | console.log, debugger, breakpoint(), pdb, dbg!, var_dump... outside tests | `debug` |
| risky | eval/exec, shell=True, innerHTML, unsafe deserialization, disabled TLS verification, MD5/SHA1, Math.random, string-built SQL, strcpy/gets/sprintf, unsafe blocks | `risky` |
| duplication | >= 6 significant lines identical to code elsewhere, or >= 8 lines with the same shape after renaming identifiers and values (tests: warning). Same meaning written differently: warning from vecgrep (similarity >= 0.6, run offline on a private mirror) | `duplication` |
| srp | function > 80 lines, > 7 parameters or complexity > 15 (warnings from 50 / 5 / 10); names with "and" and files > 600 lines warn | `srp` |
| design | UI files changed without `docs/DESIGN.md`; gradients, gradient text, glassmorphism not recorded in DESIGN.md; text contrast below WCAG AA (4.5:1, 3:1 for large text) in CSS rules and inline styles; focus outline removed without a `:focus-visible` replacement (CSS or Tailwind `outline-none`). Warnings: tap targets under 24px, hard-coded colours outside token files | `design` |
| copy | generic AI marketing words in UI files (seamless, elevate, unleash, cutting-edge...) | `copy` |
| always | conflict markers, AI attribution in commits, stray Markdown, docs contract violations | none |

An error that is genuinely correct for this task is accepted only by a line in the task block, reviewed like code:
`- Allow: <rule> <path-glob> - <reason of at least 15 characters>`. The gate prints every allowance. Never add one to silence a real problem.

Thresholds come from `.teamflow.toml` **on main** (`[srp]`, `[duplication]`, `[memory]`, `[index]` keys, defaults in `scripts/tflib/config.py`), so a branch cannot loosen its own gate. Changing them is its own task.

Design review that no gate can do (UI tasks only, Reviewer hat): render the changed screens, run the `design-qa` skill on the real page, then challenge the look with `adversarial-reviewer` against `docs/DESIGN.md` - does it read as this product or as a template? Record the screens checked and the verdict in the task's Verification. A "generic" verdict is a finding to fix, not a note.

Optional exact parser: `scripts/install.sh` installs a pinned tree-sitter backend (the only step that uses the network; runtime loads grammars cache-only). Without it, pattern extraction is used.

Self-test of the tooling: `python3 -m unittest discover -s ~/.agents/skills/team-git-workflow/tests`.

## Completion report
Per task: ID, branch, merge commit (short hash), checks run with results. Then: tasks still `todo`/`blocked`, `teamflow status` output summary, and remaining risk. Say explicitly that nothing was pushed.
