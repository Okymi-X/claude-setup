"""Semantic near-duplicate detection with vecgrep (optional, warnings only).

vecgrep writes its own index next to the files it searches, so it never sees the repository:
it searches a private mirror in <git-dir>/teamflow/semantic holding one redacted file per
function. A pre-created `.vecgrep` marker pins vecgrep's root to the mirror. Every run is
wrapped in `unshare -rn` (no network); without it the check is skipped."""
import hashlib
import json
import os
import re
import shutil
import subprocess

from . import index, security

MIN_LINES = 8
MAX_FUNCTIONS = 5000
MAX_QUERIES = 20
THRESHOLD = 0.6
_offline = None


def _offline_prefix():
    """['unshare', '-rn'] when network isolation works here, else None."""
    global _offline
    if _offline is None:
        ok = shutil.which("unshare") and subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode == 0
        _offline = ["unshare", "-rn"] if ok else []
    return _offline or None


def unavailable_reason():
    if not shutil.which("vecgrep"):
        return "vecgrep not installed"
    if not _offline_prefix():
        return "cannot isolate vecgrep from the network (unshare -rn unavailable)"
    return None


def mirror_dir():
    path = security.private_dir(os.path.join(index.store_dir(), "semantic"))
    security.private_dir(os.path.join(path, ".vecgrep"))  # pins vecgrep's project root here
    return path


def _source(top, path, start, end):
    with open(os.path.join(top, path), encoding="utf-8", errors="replace") as fh:
        lines = fh.read().split("\n")
    return security.redact("\n".join(lines[start - 1:end]), path)


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


def _name(path, start, name):
    digest = hashlib.blake2b(f"{path}:{start}:{name}".encode(), digest_size=10).hexdigest()
    return digest + os.path.splitext(path)[1].lower()


def _functions(con, must_include):
    """Functions of MIN_LINES+ lines: all of those in `must_include` paths, plus a capped corpus of the rest."""
    q = "SELECT path, name, start, end FROM symbols WHERE kind IN ('function','method') AND end - start + 1 >= ?"
    rows = [r for p in sorted(must_include) for r in con.execute(q + " AND path = ?", (MIN_LINES, p))]
    rows += con.execute(q + " ORDER BY path, start LIMIT ?", (MIN_LINES, MAX_FUNCTIONS)).fetchall()
    return list(dict.fromkeys(rows))


def sync(con, top, is_test, must_include=()):
    """Mirror functions (tests and sensitive files excluded); returns {mirror_file: (path, name, start, end)}."""
    mdir = mirror_dir()
    manifest = {}
    for path, name, start, end in _functions(con, must_include):
        if is_test(path) or security.is_sensitive_path(path) or not os.path.isfile(os.path.join(top, path)):
            continue
        fname = _name(path, start, name)
        manifest[fname] = (path, name, start, end)
        body = _source(top, path, start, end)
        target = os.path.join(mdir, fname)
        if _read(target) != body:
            security.write_private(target, body)
    for fname in os.listdir(mdir):
        if not fname.startswith(".") and fname not in manifest:
            os.remove(os.path.join(mdir, fname))
    return manifest


def _vecgrep(args, timeout):
    return subprocess.run(_offline_prefix() + ["vecgrep", "-q", "--skip-outside-root", "--index-warn-threshold", "0", *args],
                          cwd=mirror_dir(), capture_output=True, text=True, timeout=timeout)


def warm(con, top, is_test):
    """Background job: refresh the mirror and vecgrep's embeddings so gate queries stay fast."""
    if unavailable_reason():
        return
    sync(con, top, is_test)
    _vecgrep(["--index-only", "."], timeout=3600)


def similar(body, exclude):
    """[(mirror_file, score)] of functions whose meaning is close to `body`."""
    r = _vecgrep(["--json", "-k", "5", "--threshold", str(THRESHOLD), body[:4000], "."], timeout=900)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    out = []
    for line in r.stdout.splitlines():
        try:
            hit = json.loads(line)
        except ValueError:
            continue
        fname = os.path.basename(hit.get("file", ""))
        if fname and fname != exclude:
            out.append((fname, float(hit.get("score", 0))))
    return out


def _calls(body, name):
    return re.search(rf"(?<![\w$]){re.escape(name)}\s*\(", body) is not None


def _independent(top, mine, other):
    """Only cross-file pairs where neither function calls the other: same-module helpers share vocabulary."""
    path, name, body = mine
    op, oname, ostart, oend = other
    return op != path and not _calls(body, oname) and not _calls(_source(top, op, ostart, oend), name)


def check(con, top, added, rep, is_test, overlaps):
    """Warn when a function the branch adds or changes means the same as an existing one."""
    reason = unavailable_reason()
    if reason:
        rep.warn(f"semantic duplicate check skipped: {reason}")
        return
    manifest = sync(con, top, is_test, must_include=added)
    queries = 0
    for fname, (path, name, start, end) in manifest.items():
        if path not in added or not overlaps(added[path], start, end) or queries >= MAX_QUERIES:
            continue
        queries += 1
        try:
            hits = similar(_source(top, path, start, end), fname)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            rep.warn(f"semantic duplicate check failed: {e}")
            return
        body = _source(top, path, start, end)
        for other, score in hits:
            op, oname, ostart, oend = manifest.get(other, (None,) * 4)
            if op and _independent(top, (path, name, body), (op, oname, ostart, oend)):
                rep.warn(f"{path}:{start}: {name} looks like {op}:{ostart}-{oend} {oname} (semantic similarity {score:.2f}) - reuse it or extract the shared logic")
