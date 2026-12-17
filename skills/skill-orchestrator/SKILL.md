---
name: skill-orchestrator
description: Route any non-trivial task to the right installed skills (enabled or disabled) and finish it without missing mandatory steps. Use at the start of multi-step work, when unsure which skill fits, when several skills overlap, or when the user asks to use the right/all skills.
---

# Skill Orchestrator

Single entry point over ~340 installed skills. Only ~half are enabled (listed in the session) to save tokens; the rest stay installed and are found through the index.

## 1. Always-on rules (check before choosing skills)
- Coding, debugging, review, design: `project-workflow` + `developer-discipline` are mandatory (user CLAUDE.md); in a Git project add `team-git-workflow` (branch per task, gated merge, `teamflow check`) and `project-memory` (`teamflow context` at session start, `teamflow sym/show/refs/find` to read code, `teamflow mem` to remember).
- Any network traffic in security work: confirm target and authorization scope first (`/scope` command, `recon-scope-triage` skill). Never touch unlisted hosts.
- Never create arbitrary Markdown files (plans, notes, handoffs, reports). Allowed: `docs/TASKS.md` + `docs/MEMORY.md` (always), `PRD.md`, `ARCHITECTURE.md`, `RULES.md`, `DESIGN.md` (when their trigger in the docs contract is true). Skills that say "write a handoff/onboarding/summary doc" → put it in the conversation instead.
- No AI attribution in commits/PRs; no commit/push unless asked.

## 2. Find candidate skills
Index: `~/.agents/skills/skill-orchestrator/index.tsv` (columns: name, claude, codex, source, path, description).

```bash
IDX=~/.agents/skills/skill-orchestrator/index.tsv
grep -iE 'keyword1|keyword2' "$IDX" | cut -f1,2,4,6 | cut -c1-220
```
Search 2–4 synonyms of the task (e.g. `dockerfile|container|compose`). If the index is older than the latest install, rebuild: `python3 ~/.agents/skills/skill-orchestrator/scripts/build_index.py`.

## 3. Choose
- Pick **one primary** skill and **at most two** supporting skills. More skills ≠ better; each loaded skill costs context.
- Resolve overlaps with the precedence table below; prefer the user's core skills over generic library ones.
- State the chosen skills and why in one line.

| Domain | Prefer (first) | Then / instead of |
|---|---|---|
| App security review / threat model | `senior-security`, `senior-secops`, `ai-security`, `cloud-security` | — |
| Git branching / team delivery | `team-git-workflow` | `git-worktree-manager`, `merge`, `commit-craft` |
| Code review | built-in `/code-review`, `adversarial-reviewer` | `code-reviewer`, `pr-review-expert` |
| Bug fixing | `red-green-proof`, `focused-fix` | — |
| Frontend / product UI | `product-design-orchestrator` → `ui-design`, `typography`, `micro-interactions`; finish with `design-qa` | `frontend-design`, `ui-ux-pro-max`, `ui-styling`, `senior-frontend` |
| Landing pages | `landing-page-design` (+ `epic-design` for cinematic) | `landing-page-generator` |
| Cloudflare | `cloudflare` (router) → specific skill | — |
| Docker / k8s / IaC / CI | `docker-development`, `helm-chart-builder`, `kubernetes-operator`, `terraform-patterns`, `ci-cd-pipeline-builder` | `senior-devops` |
| Tests | `tdd-guide`, `pw` (Playwright family) | `senior-qa` |
| LLM / agents / MCP | built-in `claude-api`, `agent-designer`, `mcp-server-builder`, `rag-architect`, `llm-cost-optimizer` | — |
| Skills authoring / audit | `skill-creator`, `skill-security-auditor`, `skill-tester` | `write-a-skill` |

## 4. Load
- Enabled in Claude (`claude=on`): invoke with the Skill tool.
- Disabled (`claude=off`): read `<path>/SKILL.md` directly with Read and follow it; its scripts/references resolve relative to `<path>`. Mention once that it is disabled; enable permanently with `ln -s <path> ~/.claude/skills/<name>` only if the user wants.
- Load reference files lazily, only the ones the step needs.

## 5. Context and token discipline
- Large codebases: `teamflow map|sym|show|refs|deps|find` (project-memory), Serena MCP (symbol-level reads) and `vecgrep "<meaning>" <path>` (semantic search CLI) before reading whole files.
- Library/framework APIs: Context7 MCP for current docs instead of guessing versions.
- Usage/cost questions: `ccusage daily` / `ccusage session`.
- Cross-session memory: built-in auto-memory (`MEMORY.md`) is the source of truth; claude-mem (if set up) captures sessions automatically. Save only non-obvious, durable facts.
- Delegate to subagents only for genuinely independent work (user rule).

## 6. Done checklist (do not skip)
1. Every requested item addressed — re-read the user's messages, including mid-turn ones.
2. Narrowest relevant checks run; results observed, not assumed.
3. Rules from §1 respected (no stray Markdown, scope respected, no attribution).
4. Durable lesson or user preference learned? → save to auto-memory.
5. New skills installed? → add a `.sources/` manifest, run `build_index.py`, then `build_index.py --check`.
6. Final reply: outcome, files changed, checks run, remaining risk/blockers.
