"""Fast, precise code reading over the index: map, sym, show, find, refs, deps.
All output is redacted; sensitive files are never printed."""
import collections
import os
import re

from . import gitutil, index, security

MAX_SHOW = 300
ENTRY = re.compile(r"(^|/)(main|index|app|cli|server|__main__|manage|lib|mod)\.[a-z]+$")


def _con(refresh=True):
    if refresh:
        index.update(quiet=True, blocking=True)
    return index.connect()


def _lines(top, rel):
    full = os.path.join(top, rel)
    if security.is_sensitive_path(rel) or not security.inside(top, rel) or not os.path.isfile(full):
        return None
    with open(full, encoding="utf-8", errors="replace") as fh:
        return fh.read().split("\n")


def _enclosing(con, rel, line):
    r = con.execute("SELECT parent, name FROM symbols WHERE path=? AND start<=? AND end>=? ORDER BY end-start LIMIT 1", (rel, line, line)).fetchone()
    return (f"{r[0]}.{r[1]}" if r[0] else r[1]) if r else ""


def sym(name, limit=30):
    con = _con()
    q = "SELECT path,start,end,kind,parent,name,params,complexity,signature FROM symbols WHERE name=? COLLATE NOCASE ORDER BY path,start LIMIT ?"
    rows = con.execute(q, (name, limit)).fetchall() or con.execute(
        q.replace("name=? COLLATE NOCASE", "name LIKE ? ESCAPE '\\'"), ("%" + re.sub(r"([%_\\])", r"\\\1", name) + "%", limit)).fetchall()
    return [f"{p}:{a}-{b}  {k:<8} {(par + '.') if par else ''}{n}  params={pa} cx={cx}  {sig}" for p, a, b, k, par, n, pa, cx, sig in rows] or [f"no symbol matching '{name}'"]


def _resolve_spec(con, spec):
    m = re.fullmatch(r"(.+?):(\d+)(?:-(\d+))?", spec)
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
    if "::" in spec:  # path::Symbol or Class::method
        left, name = spec.rsplit("::", 1)
        q = "SELECT path,start,end FROM symbols WHERE {} = ? AND name = ? ORDER BY start LIMIT 1"
        r = con.execute(q.format("path"), (left, name)).fetchone() or con.execute(q.format("parent"), (left.split("::")[-1], name)).fetchone()
        return r if r else (None, 0, 0)
    if con.execute("SELECT 1 FROM files WHERE path=?", (spec,)).fetchone() or os.path.isfile(os.path.join(gitutil.root(), spec)):
        return spec, 1, 10**9
    rows = con.execute("SELECT path,start,end FROM symbols WHERE name=? ORDER BY kind!='function', start LIMIT 2", (spec,)).fetchall()
    if len(rows) > 1:
        gitutil.warn(f"'{spec}' is ambiguous; showing the first. Use path::{spec} to choose.")
    return rows[0] if rows else (None, 0, 0)


def show(spec, full=False):
    con, top = _con(), gitutil.root()
    rel, a, b = _resolve_spec(con, spec)
    if not rel:
        return [f"nothing matches '{spec}' (try: teamflow sym {spec})"]
    lines = _lines(top, rel)
    if lines is None:
        return [f"refusing to show {rel}: missing, outside the repository, or sensitive"]
    b = min(b, len(lines))
    if not full and b - a + 1 > MAX_SHOW:
        b = a + MAX_SHOW - 1
        tail = [f"... truncated at {MAX_SHOW} lines; use a range or --all"]
    else:
        tail = []
    body = security.redact("\n".join(lines[a - 1:b]), rel).split("\n")
    return [f"== {rel}:{a}-{b}"] + [f"{a + i:>5}  {l}" for i, l in enumerate(body)] + tail


def _hits(con, fq, limit):
    return con.execute("SELECT c.path, c.start, c.end FROM fts JOIN chunks c ON c.id = fts.rowid WHERE fts MATCH ? ORDER BY bm25(fts) LIMIT ?", (fq, limit)).fetchall()


def find(text, limit=20):
    fq = index.fts_query(text)
    if not fq:
        return ["search terms must be at least 2 characters"]
    con, top = _con(), gitutil.root()
    terms = [t.lower() for t in re.findall(r"[^\s\"]+", text) if len(t) >= 3]
    out, seen = [], set()
    for rel, a, b in _hits(con, fq, limit * 3):
        lines = _lines(top, rel) or []
        best, score = a, -1
        for n in range(a, min(b, len(lines)) + 1):
            s = sum(t in lines[n - 1].lower() for t in terms)
            if s > score:
                best, score = n, s
        if (rel, best) in seen or not lines:
            continue
        seen.add((rel, best))
        where = _enclosing(con, rel, best)
        snippet = security.redact(lines[best - 1].strip(), rel)[:200]
        out.append(f"{rel}:{best}{'  [' + where + ']' if where else ''}  {snippet}")
        if len(out) >= limit:
            break
    return out or [f"no match for '{text}'"]


def refs(name, limit=60):
    if not re.fullmatch(r"[\w$.:-]{3,}", name):
        return ["refs needs an identifier of at least 3 characters"]
    con, top = _con(), gitutil.root()
    defs = {(p, s) for p, s in con.execute("SELECT path, start FROM symbols WHERE name=?", (name,))}
    word = re.compile(rf"(?<![\w$]){re.escape(name)}(?![\w$])")
    out, seen = [], set()
    for rel, a, b in _hits(con, index.fts_query(name), 500):
        lines = _lines(top, rel) or []
        for n in range(a, min(b, len(lines)) + 1):
            if (rel, n) in seen or (rel, n) in defs or not word.search(lines[n - 1]):
                continue
            seen.add((rel, n))
            out.append(f"{rel}:{n}  {security.redact(lines[n - 1].strip(), rel)[:160]}")
    out.sort()
    return out[:limit] or [f"no references to '{name}'"]


def deps(rel):
    con = _con()
    if not con.execute("SELECT 1 FROM files WHERE path=?", (rel,)).fetchone():
        return [f"{rel} is not indexed"]
    out = [f"== {rel} imports:"]
    out += [f"  {m}{'  -> ' + r if r else ''}" for m, r in con.execute("SELECT module, resolved FROM imports WHERE path=? ORDER BY module", (rel,))] or ["  (none)"]
    out.append(f"== imported by:")
    out += [f"  {p}" for (p,) in con.execute("SELECT DISTINCT path FROM imports WHERE resolved=? ORDER BY path", (rel,))] or ["  (none found)"]
    return out


def _recent_counts(n=40):
    if not gitutil.has_commits():
        return collections.Counter()
    out = gitutil.git("log", f"-n{n}", "--name-only", "--format=", check=False)
    return collections.Counter(l for l in out.splitlines() if l)


def _map_inputs(con):
    importers = dict(con.execute("SELECT resolved, COUNT(DISTINCT path) FROM imports WHERE resolved != '' GROUP BY resolved"))
    syms = collections.defaultdict(list)
    for p, n in con.execute("SELECT path, name FROM symbols WHERE parent='' ORDER BY start"):
        syms[p].append(n)
    return importers, syms, _recent_counts()


def _map_header(files):
    langs = collections.Counter(f[1] for f in files)
    dirs = collections.Counter(_bucket(f[0]) for f in files)
    return [f"{len(files)} files, {sum(f[2] for f in files)} lines; languages: " + ", ".join(f"{l}={c}" for l, c in langs.most_common(8)),
            "Layout: " + ", ".join(f"{d} ({c})" for d, c in sorted(dirs.items())[:40])]


def _bucket(path):
    parts = path.split("/")
    return "/".join(parts[:2]) if len(parts) > 2 else (parts[0] + "/" if len(parts) == 2 else ".")


def _map_line(f, names):
    p, _, n, summary = f
    shown = ", ".join(names[:8]) + (", ..." if len(names) > 8 else "")
    return f"  {p} ({n}L)" + (f" - {summary}" if summary else "") + (f" [{shown}]" if names else "")


def repo_map(budget=6000, refresh=True):
    con = _con(refresh)
    files = con.execute("SELECT path, lang, lines, summary FROM files WHERE lang != 'binary'").fetchall()
    if not files:
        return ["(index is empty)"]
    importers, syms, recent = _map_inputs(con)

    def score(f):
        p = f[0]
        return 3 * importers.get(p, 0) + min(len(syms[p]), 20) * 0.5 + 2 * min(recent.get(p, 0), 5) + (3 if ENTRY.search(p) else 0)

    out = _map_header(files) + ["Key files (most imported, most symbols, recently changed):"]
    used = sum(len(l) for l in out)
    for f in sorted(files, key=score, reverse=True):
        line = _map_line(f, syms[f[0]])
        if used + len(line) > budget:
            out.append(f"  ... {len(files)} files total; use teamflow find/sym for the rest")
            break
        out.append(line)
        used += len(line)
    return out
