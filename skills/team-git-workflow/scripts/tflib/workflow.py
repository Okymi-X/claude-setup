"""Branch-per-task lifecycle: init, status, start, finish. Local Git only; never pushes."""
import os
import re
import subprocess

from . import docscheck, gitutil, memory, tasks

TASKS_TEMPLATE = "# Tasks\n\nFormat: team-git-workflow references/docs-contract.md. One task = one branch = one merge.\n"


def init(extra):
    top = gitutil.root()
    docs = os.path.join(top, "docs")
    os.makedirs(docs, exist_ok=True)
    want = ["TASKS.md", "MEMORY.md"]
    for w in filter(None, (x.strip() for x in extra.split(","))):
        name = w.upper().removesuffix(".MD") + ".md"
        if name not in docscheck.ALLOWED_DOCS:
            gitutil.die(f"--with: {w} is not one of {docscheck.ALLOWED_DOCS}")
        want.append(name)
    out = []
    for name in dict.fromkeys(want):
        p = os.path.join(docs, name)
        if os.path.exists(p):
            out.append(f"exists  docs/{name}")
            continue
        if name == "TASKS.md":
            body = TASKS_TEMPLATE
        elif name == "MEMORY.md":
            body = memory.TEMPLATE
        else:
            body = f"# {name[:-3].title()}\n\n" + "".join(f"## {h}\nTo fill from verified facts.\n\n" for h in docscheck.HEADINGS[name])
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(body)
        out.append(f"created docs/{name}  <- fill it with real project content")
    return out


def status():
    top, mb = gitutil.root(), gitutil.main_branch()
    out = [f"repo:     {top}", f"main:     {mb}", f"current:  {gitutil.current_branch() or '(detached)'}"]
    if not gitutil.has_commits():
        out.append("commits:  none yet (commit a baseline on main before starting tasks)")
    dirty, untracked = gitutil.tracked_dirty(), gitutil.untracked()
    out.append(f"tracked changes: {len(dirty)}   untracked: {len(untracked)}")
    out += [f"  {l}" for l in dirty[:15]]
    if gitutil.has_commits():
        merged = set(gitutil.git("branch", "--merged", mb, "--format=%(refname:short)").splitlines())
        out += [f"branch:   {b}  ({'merged' if b in merged else 'open'})"
                for b in gitutil.git("branch", "--list", "*/T-*", "--format=%(refname:short)").splitlines()]
    text = tasks.read(top)
    if text is None:
        out.append("tasks:    docs/TASKS.md missing")
        return out
    items = tasks.parse(text)
    counts = {}
    for t in items:
        counts[t["fields"].get("Status", "?")] = counts.get(t["fields"].get("Status", "?"), 0) + 1
    out.append("tasks:    " + (", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"))
    out += [f"  {t['id']} [{t['fields'].get('Status')}] {t['title']}" for t in items if t["fields"].get("Status") in ("todo", "doing", "review", "blocked")]
    return out


def _clean_args(task_id, slug, kind):
    if not re.fullmatch(r"T-\d{3,}", task_id):
        gitutil.die("task id must look like T-001")
    if kind not in tasks.TYPES:
        gitutil.die(f"--type must be one of {sorted(tasks.TYPES)}")
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")[:40].strip("-")
    if not slug:
        gitutil.die("empty slug")
    return slug


def _clean_tree(mb):
    if not gitutil.has_commits():
        gitutil.die("repository has no commits; commit a baseline on main first")
    if gitutil.current_branch() != mb:
        gitutil.die(f"start tasks from '{mb}' (currently on '{gitutil.current_branch()}')")
    if gitutil.tracked_dirty():
        gitutil.die("tracked files have uncommitted changes; do not branch over them (see SKILL.md preflight)")


def _startable(text, task_id, mb, force):
    t = tasks.find(text, task_id) if text else None
    if not t:
        gitutil.die(f"{task_id} not in docs/TASKS.md; add it on {mb} and commit before starting")
    if force:
        return
    if t["fields"].get("Status") not in ("todo", "blocked"):
        gitutil.die(f"{task_id} has status '{t['fields'].get('Status')}' (expected todo/blocked); --force to override")
    done = {x["id"] for x in tasks.parse(text) if x["fields"].get("Status") == "done"}
    pending = [d for d in re.findall(r"T-\d{3,}", t["fields"].get("Depends", "")) if d not in done]
    if pending:
        gitutil.die(f"{task_id} depends on unfinished {pending}; --force to override")


def start(task_id, slug, kind, force):
    top, mb = gitutil.root(), gitutil.main_branch()
    slug = _clean_args(task_id, slug, kind)
    _clean_tree(mb)
    text = tasks.read(top)
    _startable(text, task_id, mb, force)
    branch = f"{kind}/{task_id}-{slug}"
    if gitutil.branch_exists(branch):
        gitutil.die(f"branch {branch} already exists")
    gitutil.git("switch", "-c", branch)
    with open(tasks.path(top), "w", encoding="utf-8") as fh:
        fh.write(tasks.set_fields(text, task_id, {"Status": "doing", "Type": kind, "Branch": branch}))
    gitutil.git("add", "docs/TASKS.md")
    gitutil.git("commit", "-q", "-m", f"docs(tasks): start {task_id} [{task_id}]")
    return [f"on branch {branch}; {task_id} marked doing"]


def _run_check(cmd, where):
    print(f"--- running check on {where}: {cmd}", flush=True)
    rc = subprocess.run(cmd, shell=True).returncode
    print(f"--- exit {rc}", flush=True)
    return rc == 0


def finish(task_id, test_cmd, keep_branch):
    top, mb = gitutil.root(), gitutil.main_branch()
    t = tasks.find(tasks.read(top) or "", task_id)
    if not t:
        gitutil.die(f"{task_id} not found in docs/TASKS.md")
    branch = t["fields"].get("Branch", "-")
    if gitutil.current_branch() != branch:
        gitutil.die(f"switch to the task branch '{branch}' first (currently '{gitutil.current_branch()}')")
    rep = docscheck.run(task_id)
    rep.print("gate")
    if not rep.ok():
        gitutil.die("gate failed; fix the errors above (or add a justified '- Allow:' to the task), commit, and retry")
    if test_cmd and not _run_check(test_cmd, branch):
        gitutil.die("check failed on the task branch; nothing merged")
    if not test_cmd:
        print("WARN  no --test given: merging without an automated check (report this)")
    gitutil.git("switch", mb)
    before = gitutil.head()
    r = gitutil.run(["git", "merge", "--no-ff", "-m", f"Merge {task_id}: {t['title']}", branch], check=False)
    if r.returncode != 0:
        gitutil.run(["git", "merge", "--abort"], check=False)
        gitutil.git("switch", branch)
        gitutil.die(f"merge conflict or failure; merge aborted, back on {branch}. Run 'git merge {mb}' on the branch, resolve, re-check, retry.\n{r.stdout}{r.stderr}")
    if test_cmd and not _run_check(test_cmd, mb):
        gitutil.git("reset", "--keep", before)
        gitutil.git("switch", branch)
        gitutil.die(f"check failed on {mb} after merge; merge undone, back on {branch}")
    merge = gitutil.git("rev-parse", "--short", "HEAD")
    if not keep_branch:
        gitutil.git("branch", "-d", branch)
    return [f"merged {branch} into {mb} as {merge}" + ("" if keep_branch else "; branch deleted") + ". Nothing pushed."]
