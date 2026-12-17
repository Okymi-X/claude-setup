"""docs/ contract validation (see references/docs-contract.md) and the per-task merge gate."""
import os
import re

from . import config, gitutil, memory, security, standards, tasks
from .report import Report

ALLOWED_DOCS = ["PRD.md", "ARCHITECTURE.md", "RULES.md", "DESIGN.md", "TASKS.md", "MEMORY.md"]
HEADINGS = {
    "PRD.md": ["Problem", "Users", "Scope", "Non-goals", "Requirements", "Acceptance criteria", "Open questions"],
    "ARCHITECTURE.md": ["Overview", "Components", "Data flow", "Interfaces", "Dependencies", "Deployment", "Tradeoffs"],
    "RULES.md": ["Engineering", "Security", "Testing", "Style", "Operations"],
    "DESIGN.md": ["Workflows", "States", "Accessibility", "Decisions"],
}


STATE_NEEDS = {"blocked": "Blocker", "dropped": "Reason"}


def _structure(tasks_txt, ids, rep):
    for h in tasks.bad_headings(tasks_txt):
        rep.error(f"TASKS.md: heading '{h}' is not '## T-<nnn> <title>'")
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        rep.error(f"TASKS.md: duplicate task id {dup}")
    if [int(i[2:]) for i in ids] != sorted(int(i[2:]) for i in ids):
        rep.warn("TASKS.md: tasks are not ordered by id")


def _field_values(tag, t, rep):
    f = t["fields"]
    for k in tasks.REQUIRED_FIELDS:
        if k not in f:
            rep.error(f"{tag}: missing '- {k}:'")
    checks = (("Status", tasks.STATUSES), ("Type", tasks.TYPES))
    for key, allowed in checks:
        if f.get(key) and f[key] not in allowed:
            rep.error(f"{tag}: {key} '{f[key]}' not in {sorted(allowed)}")
    branch_rx = rf"({'|'.join(sorted(tasks.TYPES))})/{t['id']}-[a-z0-9][a-z0-9-]*"
    if f.get("Branch", "-") not in ("-", "") and not re.fullmatch(branch_rx, f["Branch"]):
        rep.error(f"{tag}: Branch '{f['Branch']}' must be <type>/{t['id']}-<slug>")
    if "Acceptance" in f and tasks.EMPTY_EVIDENCE.match(f["Acceptance"]):
        rep.error(f"{tag}: Acceptance is empty")


def _state_evidence(tag, f, rep):
    st = f.get("Status", "")
    if st == "done" and tasks.EMPTY_EVIDENCE.match(f.get("Verification", "")):
        rep.error(f"{tag}: done without real Verification (commands + observed result)")
    if st in STATE_NEEDS and not f.get(STATE_NEEDS[st]):
        rep.error(f"{tag}: {st} without '- {STATE_NEEDS[st]}:'")


def _links(tag, t, ids, rep):
    for dep in re.findall(r"T-\d{3,}", t["fields"].get("Depends", "")):
        if dep not in ids:
            rep.error(f"{tag}: depends on unknown {dep}")
    for a in t["allow"]:
        if a["rule"] not in tasks.ALLOW_RULES:
            rep.error(f"TASKS.md:{a['line']}: Allow rule '{a['rule']}' not in {sorted(tasks.ALLOW_RULES)}")
        if len(a["reason"]) < 15:
            rep.error(f"TASKS.md:{a['line']}: Allow needs a real reason (>= 15 chars)")


def _task_rules(tasks_txt, rep):
    items = tasks.parse(tasks_txt)
    ids = [t["id"] for t in items]
    _structure(tasks_txt, ids, rep)
    for t in items:
        tag = f"TASKS.md:{t['line']} {t['id']}"
        _field_values(tag, t, rep)
        _state_evidence(tag, t["fields"], rep)
        _links(tag, t, ids, rep)
    return items


def _docs_files(top, rep):
    docs = os.path.join(top, "docs")
    for name in sorted(os.listdir(docs)) if os.path.isdir(docs) else []:
        p = os.path.join(docs, name)
        if not (os.path.isfile(p) and name.endswith(".md")):
            continue
        text = open(p, encoding="utf-8", errors="replace").read()
        if any(security.find_secrets(l, name) for l in text.split("\n")):
            rep.error(f"docs/{name}: contains something that looks like a secret")
        if security.EMOJI.search(text):
            rep.error(f"docs/{name}: contains emoji")
        if name in HEADINGS:
            present = {h.strip().lower() for h in re.findall(r"^##\s+(.+)$", text, re.M)}
            missing = [h for h in HEADINGS[name] if h.lower() not in present]
            if missing:
                rep.warn(f"{name}: missing headings {missing}")


def _stray_markdown(mb, cb, rep):
    allowed = {f"docs/{d}" for d in ALLOWED_DOCS}
    if mb and cb:
        for p in gitutil.git("diff", "--name-only", "--diff-filter=A", f"{mb}...HEAD", check=False).splitlines():
            if p.lower().endswith(".md") and p not in allowed:
                rep.error(f"stray Markdown file added on this branch: {p} (use TASKS.md/MEMORY.md or the conversation)")
    for p in gitutil.untracked():
        if p.lower().endswith(".md") and p not in allowed:
            rep.warn(f"untracked Markdown file: {p} (allowed only if the user asked for it)")


def _task_gate(task_id, items, mb, cb, rep, cfg):
    t = next((x for x in items if x["id"] == task_id), None)
    if not t:
        rep.error(f"{task_id} not found in docs/TASKS.md")
        return
    rep.task = t
    f = t["fields"]
    if cb != f.get("Branch"):
        rep.error(f"{task_id}: current branch '{cb}' != task Branch '{f.get('Branch')}'")
    if f.get("Status") != "done":
        rep.error(f"{task_id}: Status must be 'done' before merge (is '{f.get('Status')}')")
    if gitutil.tracked_dirty():
        rep.error(f"{task_id}: uncommitted tracked changes; commit them on the branch first")
    if not (mb and cb):
        return
    changed = gitutil.git("diff", "--name-only", f"{mb}...HEAD", check=False).splitlines()
    if not changed:
        rep.error(f"{task_id}: branch has no commits relative to {mb}")
        return
    if "docs/TASKS.md" not in changed:
        rep.error(f"{task_id}: branch does not update docs/TASKS.md")
    code = [p for p in changed if not p.startswith("docs/")]
    if code and "docs/MEMORY.md" not in changed:
        rep.warn(f"{task_id}: code changed but docs/MEMORY.md did not - confirm no decision, pitfall or state change is worth keeping")
    standards.scan(mb, rep, cfg)


def run(task_id=None):
    top, cfg = gitutil.root(), config.load()
    rep = Report()
    tasks_txt = tasks.read(top)
    items = _task_rules(tasks_txt, rep) if tasks_txt is not None else []
    if tasks_txt is None:
        rep.error("docs/TASKS.md is missing (run: teamflow init)")
    memory.lint(top, rep, cfg)
    _docs_files(top, rep)
    mb, cb = gitutil.on_task_branch()
    _stray_markdown(mb, cb, rep)
    if task_id:
        _task_gate(task_id, items, mb, cb, rep, cfg)
    return rep
