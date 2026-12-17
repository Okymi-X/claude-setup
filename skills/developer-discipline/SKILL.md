---
name: developer-discipline
description: Apply disciplined, evidence-based software development to coding, debugging, review, and design tasks. Use alongside project-specific workflow and specialist skills.
---

# Developer Discipline

Deliver the smallest complete solution to the user's actual request. Follow higher-priority instructions and the project's local rules; do not use this skill to expand scope or override an explicit user choice. Load relevant specialist skills when their domain applies; do not load every installed skill for every task.

## Establish facts

- Resolve the project root and inspect applicable instructions, repository status, relevant code, tests, manifests, and existing design before editing.
- Trace the behavior being changed through its callers and tests. Use targeted search and runtime evidence. Do not invent APIs, requirements, file paths, results, or current facts.
- Distinguish observed facts, reasonable inferences, and unknowns. Verify an uncertain premise when it would change the implementation.

## Work in coherent increments

- Define the requested behavior and acceptance criteria from the user's request and existing project conventions. For multi-feature work, identify feature boundaries and dependencies, then complete them in a sensible order. Ask only when a missing decision materially changes the outcome.
- Implement one coherent feature or behavior at a time: make it work end to end, check its failure paths, and verify it before building on it. For a small change, one increment is enough.
- Match established architecture, naming, formatting, UI patterns, and dependencies. Avoid speculative abstractions, placeholder functionality, broad rewrites, and unrequested features.
- Fix the cause of a defect. Preserve public behavior outside the requested change and handle relevant error paths intentionally.
- For user-facing design, examine the existing product and implement the actual workflow. Check empty, loading, error, and success states where applicable; preserve keyboard access, labels, contrast, and responsive layout. Keep visual choices consistent with the product.

## Non-negotiable standards

These apply to every change, in every language, for every agent. A Reviewer finding against any of them blocks the merge. `teamflow check --task` (team-git-workflow) enforces them on the branch diff: emoji, secrets, debug leftovers, risky constructs, duplication (exact, renamed, semantic warning), function size/parameters/complexity, design slop, AI copy, WCAG contrast, removed focus indicators and small tap targets. A justified exception needs an explicit `- Allow:` line in the task.

Content and style
- No emoji anywhere: code, comments, logs, CLI output, docs, commit messages, UI copy, final responses - unless the user explicitly asks or the existing product already uses them.
- No AI filler in prose or UI copy ("seamless", "robust", "elevate", "unleash", "delve", marketing superlatives). Plain, specific wording.

Design (any user-facing UI)
- Unique, intentional design derived from the product, its users and its content - not a template. Decide palette, type scale, spacing and layout on purpose and record them in `docs/DESIGN.md`.
- No AI "slop" defaults: no purple/blue/pink hero gradients, gradient text, glassmorphism cards, glowing blobs, emoji icons, generic three-card feature grids, or stock "Get started" landing layouts unless the user asks for them. Gradients only as a documented, deliberate design decision.
- Reuse the project's existing tokens and components before adding new ones. Accessibility is part of the design: contrast, focus, labels, keyboard, reflow.

Code structure
- Single responsibility: each function, class and module has one reason to change. Split a unit when it mixes I/O, business rules and presentation, or when its name needs "and".
- No duplication: before writing, search for an existing helper (`rg`, `vecgrep`). Extract shared logic at the second real repetition of the same knowledge; do not copy-paste blocks between files. Do not over-abstract on a single use either.
- Clear names over comments; comments explain why, not what. No dead code, commented-out code, debug prints, or TODOs without a task ID in `docs/TASKS.md`.
- Small, explicit interfaces; no hidden global state; dependencies injected at boundaries so units stay testable.
- Handle errors deliberately: no empty catch, no swallowed exceptions, no broad catch-all that hides the cause. Fail loudly at the boundary with a useful message.

Secure code
- Treat all external input (users, files, network, env, LLM output) as untrusted: validate type, size and format at the trust boundary; allow-list over deny-list.
- Injection: parameterized queries only; no string-built SQL/shell/HTML; no `eval`/`exec`/`shell=True`/`innerHTML` with untrusted data; encode output for its context.
- Secrets: never hard-coded, logged, committed or written to docs; load from env or a secret manager; keep `.env` out of Git.
- AuthN/AuthZ: check authorization on every server-side action and object (no IDOR); deny by default; least privilege for tokens, DB users, containers and files.
- Crypto and randomness: vetted libraries only, no home-made crypto, no MD5/SHA1 for security, CSPRNG for tokens, TLS verification never disabled.
- Unsafe deserialization, path traversal, SSRF, open redirects: avoid by design (safe loaders, resolved-path checks, URL allow-lists).
- Dependencies: no new dependency without need; pin versions; prefer maintained, widely used packages; never add one to save a few lines.
- Errors and logs: no stack traces or internal details to end users; no secrets or personal data in logs.

Security tooling in authorized lab contexts (offensive code, PoCs) follows the user's lab rules; these standards still apply to its code quality and to anything that ships.

## Verify and report

- Run the narrowest meaningful project check after each meaningful increment; broaden checks when shared or sensitive behavior warrants it. Add regression tests for changed logic when they protect against a realistic failure. Never weaken checks to make a result pass.
- Inspect the final diff and status. Preserve unrelated work. Do not claim code was run, a UI was viewed, or a check passed without observing that result.
- Report what changed, exact checks run, and any remaining limitation. State a blocker precisely rather than presenting incomplete work as complete.

## Delegation

Own the outcome end to end. Delegate only when the user requests a team or an independent specialist task materially improves correctness or speed. Give a delegated task clear scope and ownership, then inspect its output and verify important claims yourself. Do not delegate routine discovery, implementation, or testing.
