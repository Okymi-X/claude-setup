---
name: tester
description: Run a full test pass of an app, service or lab machine with a team of tester agents, each with its own personality and its own isolated sandbox (git worktree, data directory, ports, optional VM clone). Use when the user asks to test everything, run testers, spawn QA agents, test like real users, do exploratory or persona testing, or try to break an app before a release or event.
---

# Tester team

You are the lead. You spawn one tester agent per persona, give each a sandbox nobody else touches, let them test in parallel, then check every finding yourself before you report it. The user asking for this skill is the explicit request for a team, so delegation is allowed here; ownership of the result stays with you.

## 1. Pin the target and the scope

Settle these before spawning anything. Ask only for what you cannot find.

- **What is tested**: a repository (path), a running URL, a VM (`.vmx`), or several. Read the project's `AGENTS.md`, `CLAUDE.md`, `docs/` and how it starts (README, compose file, `package.json`, `Cargo.toml`) so every tester gets the right start command.
- **What "all" means here**: list the product's main flows from the docs and routes (for a web app: sign up, sign in, the main user journey, the admin side, settings, errors). Each flow goes to at least one persona. Write this coverage map into the conversation.
- **Where traffic may go**: localhost, the sandbox's own ports, and hosts the user named. Testers never send traffic anywhere else. Attack-style personas only hit the sandbox's copy.
- **Personas**: default to the eight in [references/personas.md](references/personas.md). Drop the ones that do not fit (no Phone Pat for a CLI). The user may name personas or describe new ones; write those with the template at the end of that file.

## 2. Make one sandbox per tester

Use [scripts/sandbox.sh](scripts/sandbox.sh). It never modifies the source repository or the source VM.

```bash
S=~/.agents/skills/tester/scripts/sandbox.sh
RUN=test-$(date +%Y%m%d-%H%M)          # one id for the whole pass
export TESTER_ROOT=<scratchpad>/testers # default: ${TMPDIR:-/tmp}/testers
$S create "$RUN" nora  --repo ~/Projects/app
$S create "$RUN" vex   --repo ~/Projects/app --vm "$HOME/Virtual Machines/BOX-test/BOX-test.vmx"
$S list "$RUN"
```

Each sandbox gets:
- `worktree/`: a detached git worktree of HEAD **plus the uncommitted changes and untracked files**, so testers test what is on disk now. Dependency folders (`node_modules`) are linked from the source read only; Rust builds share one target directory per run (cargo locks it).
- `data/`, `home/`, `logs/`, `evidence/` and an `env` file: `PORT` (a free block of 10 ports), `DATA_DIR`, `HOME`, `XDG_*`, `TMPDIR`, `CARGO_TARGET_DIR`. Testers `source env` before starting anything, so databases and caches never collide.
- with `--vm`: a linked clone when the source VM has the snapshot named by `--snapshot` (default `tester-base`), else a full clone, with its MAC address cleared. VMs cost memory: clone one per persona that needs a machine, not one per persona.

Tell the user how many sandboxes and VMs you are about to create when it is more than four, or when VM clones would use more than half of the free memory or disk (`free -m`, `df -h`).

## 3. Spawn the testers

Send all Agent calls in **one message** so they run in parallel. Use `subagent_type: "general-purpose"` and no `isolation` option (the sandbox already isolates, and keeps uncommitted work). Put everything the tester needs in the prompt, because it knows nothing else:

```
You are <Name>, <one line from the persona card>.
<the full persona card from references/personas.md>

Target: <what it is and how to start it>. Coverage you own: <flows from the map>.
Sandbox: <path>. Before anything: cd <path>/worktree && set -a && . ../env && set +a.
Start the app on $PORT with its data in $DATA_DIR. Never use the source repo, another
tester's sandbox, the user's browser profile or the user's running services.
Network: only 127.0.0.1, your $PORT block<, and these hosts: ...>. Nothing else.
Browser: agent-browser or Playwright (npx playwright / web/node_modules), headless, own profile
under $HOME. Not the claude-in-chrome tools.
Do not fix code, commit, push, or edit files outside the sandbox. Save screenshots, HAR files,
logs and request/response pairs under <path>/evidence/ and cite those paths.
Stay in character: test the way <Name> would, and report in <Name>'s voice in the summary.
Finish within <budget, e.g. 45 minutes of work>.

Final answer, exactly this:
1. FINDINGS as JSON lines, one per problem:
   {"persona":"<name>","title":"...","severity":"blocker|major|minor|nit","area":"...",
    "steps":["..."],"expected":"...","actual":"...","evidence":["<path>"],"reproduced":<times>}
2. COVERAGE: each flow you tried, with passed | failed | blocked and one line why.
3. VOICE: three to six sentences, in character, on how the product felt.
```

For more than about five testers, or when the user asks for it, a Workflow script may run the pass instead (the user invoking this skill counts as opting in); keep it under ten agents unless they ask for more.

## 4. Check, merge, report

Do not forward tester output as is.

1. **Reproduce** every blocker and major yourself in the tester's sandbox, from its steps. A finding you cannot reproduce is reported as "not reproduced" or dropped, never upgraded.
2. **Merge duplicates** across personas; keep the clearest steps and list every persona that hit it (several personas hitting one thing raises its priority).
3. **Find the cause** for confirmed findings when it is quick: file and line, so the report is actionable. Do not fix unless the user asks.
4. **Report in the conversation** (no report files): findings first, most severe first, with steps, evidence paths and personas; then the coverage map with what passed, failed or was never reached; then one short voice line per persona; then what was not tested and why.

## 5. Clean up

```bash
$S destroy "$RUN"            # every sandbox of the run: worktrees, VM clones, data
$S destroy "$RUN" vex        # one tester
```

Keep sandboxes while the user is still reading the findings (evidence lives there); destroy them when they say so or at the end of the session, and say which you kept.

## Rules

- Only targets the user owns or named. Lab, CTF and machine targets stay inside their lab network; "Vex" and "Omar" break the sandbox copy, never a shared or production service.
- No real credentials or personal data in test accounts; generate them (`tester+nora@example.test`).
- Never claim a flow passed unless a tester or you observed it. Unrun flows are listed as not tested.
- No commits, pushes or AI attribution lines. No new Markdown files in the project.
