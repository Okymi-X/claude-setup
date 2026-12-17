"""Thin, read-mostly wrappers around the git CLI. Every repository fact comes from here."""
import os
import subprocess
import sys


class TeamflowError(Exception):
    """A user-facing failure; the CLI prints it and exits non-zero."""


def die(msg):
    raise TeamflowError(msg)


def run(args, check=True, cwd=None):
    r = subprocess.run(args, text=True, capture_output=True, cwd=cwd, errors="replace")
    if check and r.returncode != 0:
        die(f"{' '.join(args)} failed:\n{(r.stderr or r.stdout).strip()}")
    return r


def git(*args, check=True):
    return run(["git", "-c", "core.quotepath=off", *args], check=check).stdout.strip()


def ok(*args):
    return run(["git", *args], check=False).returncode == 0


def in_repo():
    return ok("rev-parse", "--show-toplevel")


def root():
    r = run(["git", "rev-parse", "--show-toplevel"], check=False)
    if r.returncode != 0:
        die("not inside a Git repository")
    return r.stdout.strip()


def git_dir():
    """Per-worktree git directory (absolute): private, never committed, never pushed."""
    return git("rev-parse", "--path-format=absolute", "--git-dir")


def has_commits():
    return ok("rev-parse", "--verify", "-q", "HEAD")


def head():
    return git("rev-parse", "HEAD", check=False) or None


def current_branch():
    return git("symbolic-ref", "--short", "-q", "HEAD", check=False) or None


def branch_exists(name):
    return ok("rev-parse", "--verify", "-q", f"refs/heads/{name}")


def main_branch():
    cfg = git("config", "--get", "teamflow.main", check=False)
    if cfg:
        return cfg
    for name in ("main", "master"):
        if branch_exists(name):
            return name
    if not has_commits():
        return current_branch() or "main"
    die("no 'main' or 'master' branch; set one with: git config teamflow.main <branch>")


def on_task_branch():
    """(main, current) when HEAD is a branch other than main, else (main, None)."""
    if not has_commits():
        return None, None
    mb, cb = main_branch(), current_branch()
    return mb, (cb if cb and cb != mb else None)


def tracked_dirty():
    return [l for l in git("status", "--porcelain", "--untracked-files=no").splitlines() if l.strip()]


def untracked():
    return [l[3:] for l in git("status", "--porcelain").splitlines() if l.startswith("??")]


def listed_files():
    """Tracked plus untracked-but-not-ignored paths, relative to the root."""
    out = run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root()).stdout
    return sorted({p for p in out.split("\0") if p})


def show(rev_path):
    r = run(["git", "show", rev_path], check=False)
    return r.stdout if r.returncode == 0 else None


def warn(msg):
    print(f"teamflow: {msg}", file=sys.stderr)


def rel(path, top):
    return os.path.relpath(os.path.abspath(path), top)
