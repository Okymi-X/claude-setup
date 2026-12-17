"""Merge gate over the lines a task branch adds: emoji, secrets, debug leftovers, risky calls,
duplication (exact, renamed, semantic), single-responsibility metrics, commit hygiene; design and
accessibility rules live in design.py.
Anything that is not clearly wrong but needs a human decision is an error that a task can
accept explicitly with `- Allow: <rule> <path-glob> - <reason>` in docs/TASKS.md."""
import collections
import os
import re

from . import design, extract, gitutil, index, security, semantic

CONFLICT = re.compile(r"^(<{7}|>{7}|={7})( |$)")
DEBUG = re.compile(r"\bconsole\.(log|debug|trace)\(|\bdebugger\s*;|\bbreakpoint\(\)|pdb\.set_trace|\bdbg!\(|\bvar_dump\(|\bprint_r\(|\bdd\(|fmt\.Print(ln)?\(\"DEBUG")
RISKY = re.compile(r"\beval\(|\bexec\(|shell\s*=\s*True|\bos\.system\(|\bpopen\(|\.innerHTML\s*=|\bouterHTML\s*=|dangerouslySetInnerHTML|document\.write\(|"
                   r"pickle\.loads?\(|marshal\.loads?\(|yaml\.load\((?![^)]*SafeLoader)|verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify:\s*true|"
                   r"\bmd5\(|hashlib\.md5|\bsha1\(|hashlib\.sha1|Math\.random\(|\bstrcpy\(|\bgets\(|\bsprintf\(|unsafe\s*\{|"
                   r"(execute|query|raw)\(\s*(f[\"']|[\"'][^\"']*[\"']\s*(%|\+|\.format))")
SMELL_NAME = re.compile(r"(_and_|[a-z0-9]And[A-Z])")
ATTRIBUTION = re.compile(r"(?im)^(co-authored-by:.*(claude|anthropic|openai|codex|gemini|copilot|cursor)|.*generated (with|by) .*(claude|ai|gpt|gemini|copilot))")


def added_lines(mb):
    """{path: {line_no: text}} for lines added on HEAD relative to the merge base with main."""
    out = collections.defaultdict(dict)
    path, ln = None, 0
    for line in gitutil.git("diff", "-U0", "--no-color", "--no-ext-diff", f"{mb}...HEAD", check=False).split("\n"):
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            ln = int(m.group(1)) if m else 0
        elif path and line.startswith("+"):
            out[path][ln] = line[1:]
            ln += 1
    return out


def _is_code(path):
    return extract.language(path) not in ("markdown", "config", "other", "html", "css")


def _error_or_test_warn(rep, test, msg, rule, path):
    if test:
        rep.warn(msg)
    else:
        rep.error(msg, rule, path)


def _text_rules(where, path, text, rep, test):
    if security.EMOJI.search(text):
        rep.error(f"{where}: emoji (forbidden in code, docs, logs, UI copy)", "emoji", path)
    if CONFLICT.match(text):
        rep.error(f"{where}: merge conflict marker")
    for rule, _ in security.find_secrets(text, path):
        _error_or_test_warn(rep, test, f"{where}: possible secret ({rule})", "secret", path)


def _code_rules(where, path, text, rep, test):
    if not test and DEBUG.search(text):
        rep.error(f"{where}: debug leftover", "debug", path)
    risky = RISKY.search(text)
    if risky:
        rep.error(f"{where}: security-sensitive construct '{risky.group(0)}' - replace it or justify with an Allow", "risky", path)


def _line_rules(path, lines, rep):
    test, code = extract.is_test(path), _is_code(path)
    for n, text in sorted(lines.items()):
        where = f"{path}:{n}"
        _text_rules(where, path, text, rep, test)
        if code:
            _code_rules(where, path, text, rep, test)


def _overlaps(lines, a, b):
    return any(a <= n <= b for n in lines)


def _clone_regions(con, path, lines):
    """{(other_path, kind): [a, b, oa, ob]} merged regions where added lines match code elsewhere."""
    regions = {}
    for h, a, b, kind in con.execute("SELECT hash, start, end, kind FROM windows WHERE path=?", (path,)):
        if not _overlaps(lines, a, b):
            continue
        for op, oa, ob in con.execute("SELECT path, start, end FROM windows WHERE hash=? AND kind=? AND NOT (path=? AND start=?)", (h, kind, path, a)):
            if op == path and not (ob < a or oa > b):
                continue  # overlapping self-match
            r = regions.setdefault((op, kind), [a, b, oa, ob])
            r[0], r[1], r[2], r[3] = min(r[0], a), max(r[1], b), min(r[2], oa), max(r[3], ob)
    return regions


def _duplication(con, added, rep):
    for path, lines in added.items():
        regions = _clone_regions(con, path, lines)
        for (op, kind), (a, b, oa, ob) in sorted(regions.items()):
            if kind == 1 and (op, 0) in regions:
                continue  # already reported as an exact copy
            if op == path and oa <= b and a <= ob:
                continue  # repeated structure inside one block, not a copy of other code
            what = "duplicates" if kind == 0 else "is a renamed copy of"
            msg = f"{path}:{a}-{b}: {what} {op}:{oa}-{ob} - extract a shared unit or reuse the existing one"
            _error_or_test_warn(rep, extract.is_test(path), msg, "duplication", path)


def _srp(con, added, rep, cfg):
    s = cfg["srp"]
    for path, lines in added.items():
        test = extract.is_test(path)
        rows = con.execute("SELECT name, kind, start, end, params, complexity, parent FROM symbols WHERE path=? AND kind IN ('function','method')", (path,)).fetchall()
        for name, kind, a, b, params, cx, parent in rows:
            if not _overlaps(lines, a, b):
                continue
            where, full = f"{path}:{a}", f"{parent + '.' if parent else ''}{name}"
            for value, warn_at, max_at, what in ((b - a + 1, s["warn_function_lines"], s["max_function_lines"], "lines"),
                                                (params, s["warn_params"], s["max_params"], "parameters"),
                                                (cx, s["warn_complexity"], s["max_complexity"], "branches (complexity)")):
                msg = f"{where}: {full} has {value} {what}"
                if value > max_at and not test:
                    rep.error(f"{msg} (max {max_at}) - split it by responsibility", "srp", path)
                elif value > warn_at:
                    rep.warn(f"{msg} (aim <= {warn_at})")
            if SMELL_NAME.search(name) and not test:
                rep.warn(f"{where}: '{name}' names two jobs - single responsibility?")
        n = con.execute("SELECT lines FROM files WHERE path=?", (path,)).fetchone()
        if n and n[0] > s["warn_file_lines"] and not test:
            rep.warn(f"{path}: {n[0]} lines - consider splitting the module by responsibility")


def _commits(mb, rep):
    msgs = gitutil.git("log", "--format=%B", f"{mb}..HEAD", check=False)
    if security.EMOJI.search(msgs):
        rep.error("commit message contains emoji")
    if ATTRIBUTION.search(msgs):
        rep.error("commit message contains AI attribution")


def _gitleaks(top, mb, added, rep):
    found = security.gitleaks_range(top, f"{mb}..HEAD")
    if found is None:
        rep.warn("gitleaks not available; secret scan used built-in patterns only")
        return
    for path, line, rule in found:
        if path in added and line in added[path] and security.find_secrets(added[path][line], path):
            continue  # already reported by the built-in scan
        msg = f"{path}:{line}: gitleaks {rule}"
        _error_or_test_warn(rep, extract.is_test(path), msg, "secret", path)


def scan(mb, rep, cfg):
    top = gitutil.root()
    added = {p: l for p, l in added_lines(mb).items() if os.path.isfile(os.path.join(top, p))}
    for path, lines in added.items():
        _line_rules(path, lines, rep)
    design.check(top, added, rep)
    if ".teamflow.toml" in added:
        rep.warn(".teamflow.toml changed: new thresholds apply only after merge; Reviewer must justify any loosening")
    index.update(quiet=True)
    con = index.connect()
    try:
        _duplication(con, added, rep)
        _srp(con, added, rep, cfg)
        semantic.check(con, top, added, rep, extract.is_test, _overlaps)
    finally:
        con.close()
    _commits(mb, rep)
    _gitleaks(top, mb, added, rep)
