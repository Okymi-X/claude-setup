# Tasks

Format: team-git-workflow references/docs-contract.md. One task = one branch = one merge.

## T-001 Index files in parallel
- Status: done
- Type: perf
- Branch: perf/T-001-parallel-index
- Depends: -
- Acceptance: first full index of a 1700-file repo completes in under 4s on 12 cores with identical results
- Verification: `teamflow index --rebuild` on a 1722-file repo: 9.29s -> 2.26s, identical counts (files, symbols, windows, imports, chunks); unittest 19 OK

## T-002 Exact parsing with tree-sitter
- Status: done
- Type: feat
- Branch: feat/T-002-tree-sitter
- Depends: -
- Acceptance: symbols, ranges, params and complexity come from tree-sitter for 19 languages when the venv exists, regex fallback otherwise, no network at runtime
- Verification: `unittest` -> 22 OK incl. offline run under `unshare -rn`; perf1 rebuild 4.08s, 15337 symbols vs 9881 with patterns; TS brace-in-string range 2-6 exact

## T-003 Detect renamed copy-paste
- Status: done
- Type: feat
- Branch: feat/T-003-renamed-clones
- Depends: -
- Acceptance: a block copied with renamed identifiers and literals fails the gate as duplication
- Verification: `unittest` -> 24 OK (renamed invoice/order copy fails gate, repetitive 20-row table does not); perf1: 37 renamed-only clone groups, 3 sampled all genuine near-duplicates

## T-004 Warn on semantic near-duplicates
- Status: done
- Type: feat
- Branch: feat/T-004-semantic-duplicates
- Depends: -
- Acceptance: a new function whose meaning matches an existing one is reported as a warning via vecgrep when available
- Verification: `unittest` -> 25 OK (rewritten invoice function warned, repo status clean, no .vecgrep at root); perf1 gate 3.4s warm, probe compared to 4984 functions, best 0.54 so correctly no warning

## T-005 Automated design and accessibility checks
- Status: done
- Type: feat
- Branch: feat/T-005-design-a11y
- Depends: -
- Acceptance: low contrast pairs, removed focus outlines and tiny tap targets are reported; Reviewer design review is documented
- Verification: `unittest` -> 30 OK (#999 on #fff 2.85:1 fails, #333 passes, large #aaa 2.32:1 fails vs #888 3.54:1 passes, outline none on :focus fails unless :focus-visible ring, Tailwind outline-none fails, 18px .btn warns)

## T-006 Cut duplicate-check false positives
- Status: done
- Type: fix
- Branch: fix/T-006-duplicate-false-positives
- Depends: T-003, T-004
- Acceptance: no clone region reported against itself; semantic warnings only across files and never between a caller and its callee
- Verification: `unittest` -> 32 OK; both new tests fail on the previous code (self-copy lib/cases.py:2-48, same-file caller warning) and pass with the fix
