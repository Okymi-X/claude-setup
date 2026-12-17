#!/usr/bin/env python3
"""teamflow - team-style Git workflow, docs contract, quality gate, project index and memory.

Workflow:  status | init [--with PRD,...] | check [--task T-001] | start T-001 slug [--type feat] | finish T-001 [--test CMD]
Context:   context [--hook] [--budget N]          session-start brief (memory, tasks, changes, code map)
Code:      index [--rebuild] | map | sym NAME | show SPEC | find TEXT | refs NAME | deps PATH
Memory:    mem add decision|pitfall|command TEXT [--task T-001] | mem state LINE... | mem search TERMS

Local only: never pushes. Index lives in <git-dir>/teamflow (private, never committed).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(os.path.dirname(HERE), ".venv")
VENV_PY = os.path.join(VENV, "bin", "python")
if os.path.isfile(VENV_PY) and os.path.realpath(sys.prefix) != os.path.realpath(VENV) and not os.environ.get("TEAMFLOW_NO_VENV"):
    os.execv(VENV_PY, [VENV_PY, os.path.abspath(__file__), *sys.argv[1:]])  # optional tree-sitter backend
sys.path.insert(0, HERE)

from tflib import config, context, docscheck, extract, gitutil, index, memory, query, semantic, workflow  # noqa: E402


def _parser():
    p = argparse.ArgumentParser(prog="teamflow", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("status")
    s.add_parser("init").add_argument("--with", dest="with_", default="", help="extra docs: PRD,ARCHITECTURE,RULES,DESIGN")
    s.add_parser("check").add_argument("--task")
    st = s.add_parser("start")
    st.add_argument("task")
    st.add_argument("slug")
    st.add_argument("--type", default="feat")
    st.add_argument("--force", action="store_true")
    f = s.add_parser("finish")
    f.add_argument("task")
    f.add_argument("--test", help="shell command run on the branch and again on main after merge")
    f.add_argument("--keep-branch", action="store_true")
    c = s.add_parser("context")
    c.add_argument("--hook", action="store_true", help="silent outside opted-in projects; never blocks on indexing")
    c.add_argument("--budget", type=int, default=9000)
    i = s.add_parser("index")
    i.add_argument("--rebuild", action="store_true")
    i.add_argument("--quiet", action="store_true")
    i.add_argument("--no-wait", action="store_true", help="skip if another index run holds the lock")
    i.add_argument("--semantic", action="store_true", help="also warm the vecgrep mirror used by the semantic duplicate check")
    s.add_parser("map").add_argument("--budget", type=int, default=8000)
    s.add_parser("sym").add_argument("name")
    sh = s.add_parser("show")
    sh.add_argument("spec")
    sh.add_argument("--all", action="store_true")
    fd = s.add_parser("find")
    fd.add_argument("text", nargs="+")
    fd.add_argument("--limit", type=int, default=20)
    s.add_parser("refs").add_argument("name")
    s.add_parser("deps").add_argument("path")
    m = s.add_parser("mem").add_subparsers(dest="mcmd", required=True)
    ma = m.add_parser("add")
    ma.add_argument("kind", choices=sorted(memory.KIND_SECTION))
    ma.add_argument("text")
    ma.add_argument("--task")
    ma.add_argument("--force", action="store_true")
    m.add_parser("state").add_argument("lines", nargs="+")
    m.add_parser("search").add_argument("terms", nargs="+")
    return p


def _dispatch(a):
    if a.cmd == "check":
        rep = docscheck.run(a.task)
        rep.print("check")
        return 0 if rep.ok() else 1
    if a.cmd == "index":
        r = index.rebuild() if a.rebuild else index.update(quiet=a.quiet, blocking=not a.no_wait)
        if a.semantic and r is not None:
            semantic.warm(index.connect(), gitutil.root(), extract.is_test)
        return 0 if r is not None or a.no_wait else 1
    handlers = {
        "status": lambda: workflow.status(),
        "init": lambda: workflow.init(a.with_),
        "start": lambda: workflow.start(a.task, a.slug, a.type, a.force),
        "finish": lambda: workflow.finish(a.task, a.test, a.keep_branch),
        "context": lambda: context.brief(a.budget, a.hook),
        "map": lambda: query.repo_map(a.budget),
        "sym": lambda: query.sym(a.name),
        "show": lambda: query.show(a.spec, a.all),
        "find": lambda: query.find(" ".join(a.text), a.limit),
        "refs": lambda: query.refs(a.name),
        "deps": lambda: query.deps(a.path),
        "mem": lambda: {
            "add": lambda: [memory.add(a.kind, a.text, config.load(), a.task, a.force)],
            "state": lambda: [memory.set_state(a.lines, config.load())],
            "search": lambda: memory.search(" ".join(a.terms)),
        }[a.mcmd](),
    }
    for line in handlers[a.cmd]():
        print(line)
    return 0


def main():
    a = _parser().parse_args()
    try:
        return _dispatch(a)
    except gitutil.TeamflowError as e:
        if getattr(a, "hook", False):
            return 0  # a session-start hook must never break the session
        print(f"teamflow: {e}", file=sys.stderr)
        return 1
    except Exception:
        if getattr(a, "hook", False):
            return 0
        raise


if __name__ == "__main__":
    sys.exit(main())
