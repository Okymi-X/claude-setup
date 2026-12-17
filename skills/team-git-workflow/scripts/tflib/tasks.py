"""docs/TASKS.md model: parsing, field updates, and per-task gate allowances."""
import fnmatch
import os
import re

STATUSES = {"todo", "doing", "review", "done", "blocked", "dropped"}
TYPES = {"feat", "fix", "refactor", "docs", "test", "chore", "perf"}
REQUIRED_FIELDS = ["Status", "Type", "Branch", "Depends", "Acceptance", "Verification"]
ALLOW_RULES = {"secret", "duplication", "srp", "emoji", "design", "copy", "risky", "debug"}
TASK_HEAD = re.compile(r"^## (T-\d{3,})\s+(.+?)\s*$")
FIELD = re.compile(r"^- ([A-Za-z]+):\s*(.*)$")
ALLOW = re.compile(r"^- Allow:\s*(\S+)\s+(\S+)\s+-\s+(.+)$")
EMPTY_EVIDENCE = re.compile(
    r"^\s*(-|tbd|todo|n/?a|none|ok|done|verified|tests? pass(ed|es)?|works|passed|all good)?\s*\.?\s*$", re.I)


def path(top):
    return os.path.join(top, "docs", "TASKS.md")


def read(top):
    p = path(top)
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else None


def parse(text):
    tasks, cur = [], None
    for n, line in enumerate((text or "").splitlines(), 1):
        m = TASK_HEAD.match(line)
        if m:
            cur = {"id": m.group(1), "title": m.group(2), "line": n, "fields": {}, "allow": []}
            tasks.append(cur)
        elif line.startswith("## "):
            cur = None
        elif cur is not None:
            a = ALLOW.match(line)
            if a:
                cur["allow"].append({"rule": a.group(1), "glob": a.group(2), "reason": a.group(3).strip(), "line": n})
                continue
            f = FIELD.match(line)
            if f:
                cur["fields"][f.group(1)] = f.group(2).strip()
    return tasks


def find(text, task_id):
    return next((t for t in parse(text) if t["id"] == task_id), None)


def bad_headings(text):
    return [l for l in (text or "").splitlines() if l.startswith("## ") and not TASK_HEAD.match(l)]


def set_fields(text, task_id, updates):
    """Rewrite '- Key: value' lines of one task block; append missing keys. Returns new text or None."""
    lines = text.splitlines()
    start = end = None
    for i, l in enumerate(lines):
        m = TASK_HEAD.match(l)
        if m and m.group(1) == task_id:
            start = i
        elif start is not None and l.startswith("## "):
            end = i
            break
    if start is None:
        return None
    end = len(lines) if end is None else end
    pending = dict(updates)
    for i in range(start + 1, end):
        f = FIELD.match(lines[i])
        if f and f.group(1) in pending:
            lines[i] = f"- {f.group(1)}: {pending.pop(f.group(1))}"
    at = end
    while at - 1 > start and not lines[at - 1].strip():
        at -= 1
    for k, v in pending.items():
        lines.insert(at, f"- {k}: {v}")
        at += 1
    return "\n".join(lines) + "\n"


def allowance(task, rule, file_path):
    """The reason a task explicitly accepts `rule` on `file_path`, or None."""
    for a in (task or {}).get("allow", []):
        if a["rule"] == rule and fnmatch.fnmatch(file_path, a["glob"]):
            return a["reason"]
    return None
