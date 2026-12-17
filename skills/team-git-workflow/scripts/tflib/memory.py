"""Durable project memory in docs/MEMORY.md: structured writes, duplicate and secret
refusal, search across docs/, and hygiene lint (stale references, size, missing dates).
docs/MEMORY.md is committed and shared by every agent; it is the single source of truth."""
import datetime
import os
import re

from . import gitutil, security

HEADINGS = ["Current state", "Decisions", "Pitfalls", "Commands"]
KIND_SECTION = {"decision": "Decisions", "pitfall": "Pitfalls", "command": "Commands"}
PATH_REF = re.compile(r"`([\w@~][\w./@~-]*(?:/[\w./@~-]*|\.[A-Za-z0-9]{1,6}))`")
DATED = re.compile(r"^- \d{4}-\d{2}-\d{2}\b")
TEMPLATE = "# Memory\n\n## Current state\n- Not started.\n\n## Decisions\n\n## Pitfalls\n\n## Commands\n"


def path(top):
    return os.path.join(top, "docs", "MEMORY.md")


def read(top):
    p = path(top)
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else None


def sections(lines):
    """{heading: (first_body_index, end_index)} for '## ' sections."""
    out, cur = {}, None
    for i, l in enumerate(lines):
        if l.startswith("## "):
            if cur:
                out[cur[0]] = (cur[1], i)
            cur = (l[3:].strip(), i + 1)
    if cur:
        out[cur[0]] = (cur[1], len(lines))
    return out


def _words(s):
    return {w for w in re.findall(r"[a-z0-9_]{3,}", s.lower())}


def similarity(a, b):
    wa, wb = _words(a), _words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def validate(entry, cfg):
    entry = entry.strip()
    if not entry or "\n" in entry:
        gitutil.die("a memory entry is one non-empty line")
    if len(entry) > cfg["memory"]["max_entry_chars"]:
        gitutil.die(f"entry longer than {cfg['memory']['max_entry_chars']} chars; keep memory concise")
    if security.find_secrets(entry):
        gitutil.die("entry looks like it contains a secret; memory never stores credentials")
    if security.EMOJI.search(entry):
        gitutil.die("entry contains emoji")
    return entry


def _load(top):
    text = read(top)
    if text is None:
        gitutil.die("docs/MEMORY.md missing (run: teamflow init)")
    lines = text.rstrip("\n").split("\n")
    secs = sections(lines)
    missing = [h for h in HEADINGS if h not in secs]
    if missing:
        gitutil.die(f"docs/MEMORY.md lacks headings {missing}; fix the file first")
    return lines, secs


def _write(top, lines):
    with open(path(top), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines).rstrip("\n") + "\n")


def add(kind, entry, cfg, task=None, force=False):
    top = gitutil.root()
    entry = validate(entry, cfg)
    if task and not re.fullmatch(r"T-\d{3,}", task):
        gitutil.die("--task must look like T-001")
    lines, secs = _load(top)
    a, b = secs[KIND_SECTION[kind]]
    for l in lines[a:b]:
        if l.startswith("- ") and similarity(l, entry) >= 0.7 and not force:
            gitutil.die(f"similar entry already exists, update it instead (or --force):\n  {l}")
    prefix = "" if kind == "command" else datetime.date.today().isoformat() + (f" {task}" if task else "") + ": "
    at = b
    while at - 1 >= a and not lines[at - 1].strip():
        at -= 1
    lines.insert(at, f"- {prefix}{entry}")
    if at == b and b < len(lines) - 1:
        lines.insert(at + 1, "")
    _write(top, lines)
    return f"added to {KIND_SECTION[kind]}: - {prefix}{entry}"


def set_state(entries, cfg):
    top = gitutil.root()
    body = [f"- {validate(e, cfg)}" for e in entries]
    lines, secs = _load(top)
    a, b = secs["Current state"]
    lines[a:b] = body + [""]
    _write(top, lines)
    return "Current state replaced:\n" + "\n".join(body)


def search(query):
    top = gitutil.root()
    terms = [t.lower() for t in query.split() if t]
    out = []
    docs = os.path.join(top, "docs")
    for name in sorted(os.listdir(docs)) if os.path.isdir(docs) else []:
        if not name.endswith(".md"):
            continue
        with open(os.path.join(docs, name), encoding="utf-8", errors="replace") as fh:
            for n, l in enumerate(fh, 1):
                if all(t in l.lower() for t in terms):
                    out.append(f"docs/{name}:{n}: {security.redact(l.rstrip(), name)[:200]}")
    return out or [f"nothing in docs/ matches '{query}'"]


def _lint_structure(lines, secs, rep, cfg):
    missing = [h for h in HEADINGS if h not in secs]
    if missing:
        rep.error(f"MEMORY.md: missing headings {missing}")
    if len(lines) > cfg["memory"]["max_lines"]:
        rep.warn(f"MEMORY.md has {len(lines)} lines (> {cfg['memory']['max_lines']}): compact it - merge duplicates, drop obsolete entries")
    a, b = secs.get("Current state", (0, 0))
    if not any(l.strip() for l in lines[a:b]):
        rep.warn("MEMORY.md: Current state is empty; the next session starts blind")


def _bullets(lines, secs, heading):
    a, b = secs.get(heading, (0, 0))
    return [(i + 1, lines[i]) for i in range(a, b) if lines[i].startswith("- ")]


def _lint_entries(lines, secs, rep):
    for n, l in _bullets(lines, secs, "Decisions"):
        if not DATED.match(l):
            rep.warn(f"MEMORY.md:{n}: decision without a date (- YYYY-MM-DD T-xxx: ...)")
    for heading in ("Decisions", "Pitfalls"):
        bullets = _bullets(lines, secs, heading)
        for i, (n1, l1) in enumerate(bullets):
            for n2, _ in (x for x in bullets[i + 1:] if similarity(l1, x[1]) >= 0.85):
                rep.warn(f"MEMORY.md:{n2}: near-duplicate of line {n1}; merge them")


def _lint_refs(top, lines, rep):
    for n, l in enumerate(lines, 1):
        for ref in PATH_REF.findall(l):
            target = ref.rstrip("/")
            if "://" in ref or not security.inside(top, target or "."):
                continue
            if not os.path.exists(os.path.join(top, target)):
                rep.warn(f"MEMORY.md:{n}: references `{ref}` which no longer exists - update or remove the entry")


def lint(top, rep, cfg):
    text = read(top)
    if text is None:
        rep.error("docs/MEMORY.md is missing (run: teamflow init)")
        return
    lines = text.split("\n")
    secs = sections(lines)
    _lint_structure(lines, secs, rep, cfg)
    _lint_entries(lines, secs, rep)
    _lint_refs(top, lines, rep)
