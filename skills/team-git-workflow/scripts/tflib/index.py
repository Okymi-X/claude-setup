"""Local project index in <git-dir>/teamflow/index.sqlite.

Security model:
- lives inside the per-worktree git directory: never committed, never pushed;
- directory 0700, database 0600; refuses symlinked storage;
- indexes only git-listed files (respects .gitignore), never sensitive files
  (.env, keys, credentials...), never symlinks leaving the repository, never binaries;
- full-text index is contentless (FTS5): no copy of the code is stored,
  snippets are read live from the working tree and redacted on output;
- every query is parameterized; search input is quoted before reaching FTS5.
"""
import concurrent.futures
import contextlib
import fcntl
import os
import posixpath
import re
import sqlite3
import time

from . import config, extract, gitutil, security

SCHEMA_VERSION = "4"
CHUNK, STEP = 50, 40
PARALLEL_MIN = 64
SKIP_DIRS = re.compile(r"(^|/)(node_modules|bower_components|vendor|third_party|dist|build|out|target|coverage|\.next|\.nuxt|\.svelte-kit|\.venv|venv|env|__pycache__|\.mypy_cache|\.pytest_cache|\.tox|\.gradle|Pods|DerivedData)/")
SKIP_FILES = re.compile(r"(\.min\.(js|css)|\.map|package-lock\.json|yarn\.lock|pnpm-lock\.yaml|Cargo\.lock|poetry\.lock|composer\.lock|Gemfile\.lock|go\.sum|uv\.lock|\.(png|jpe?g|gif|webp|ico|pdf|zip|gz|tgz|bz2|xz|7z|jar|so|dylib|dll|exe|bin|woff2?|ttf|otf|mp[34]|wav|mov|sqlite3?|db|pyc|class|o|a))$", re.I)


def store_dir():
    return security.private_dir(os.path.join(gitutil.git_dir(), "teamflow"))


def db_path():
    return os.path.join(store_dir(), "index.sqlite")


SCHEMA = """
    CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE files(id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, lang TEXT, size INT, mtime_ns INT, lines INT, summary TEXT);
    CREATE TABLE symbols_t(file_id INT REFERENCES files(id) ON DELETE CASCADE, name TEXT, kind TEXT, parent TEXT,
                           start INT, end INT, params INT, complexity INT, signature TEXT);
    CREATE INDEX symbols_name ON symbols_t(name COLLATE NOCASE);
    CREATE INDEX symbols_file ON symbols_t(file_id);
    CREATE TABLE imports_t(file_id INT REFERENCES files(id) ON DELETE CASCADE, module TEXT, resolved TEXT);
    CREATE INDEX imports_file ON imports_t(file_id);
    CREATE INDEX imports_resolved ON imports_t(resolved);
    CREATE TABLE windows_t(hash INT, file_id INT REFERENCES files(id) ON DELETE CASCADE, start INT, end INT, kind INT);
    CREATE INDEX windows_hash ON windows_t(hash);
    CREATE INDEX windows_file ON windows_t(file_id);
    CREATE TABLE chunks_t(id INTEGER PRIMARY KEY, file_id INT REFERENCES files(id) ON DELETE CASCADE, start INT, end INT);
    CREATE INDEX chunks_file ON chunks_t(file_id);
    CREATE VIEW symbols AS SELECT f.path, s.* FROM symbols_t s JOIN files f ON f.id = s.file_id;
    CREATE VIEW imports AS SELECT f.path, i.* FROM imports_t i JOIN files f ON f.id = i.file_id;
    CREATE VIEW windows AS SELECT f.path, w.* FROM windows_t w JOIN files f ON f.id = w.file_id;
    CREATE VIEW chunks AS SELECT c.id, f.path, c.start, c.end FROM chunks_t c JOIN files f ON f.id = c.file_id;
    CREATE VIRTUAL TABLE fts USING fts5(body, content='', contentless_delete=1, tokenize='unicode61 remove_diacritics 2');
"""


def _open(path):
    if os.path.islink(path):
        raise PermissionError(f"refusing symlinked index {path}")
    os.close(os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600))
    os.chmod(path, 0o600)
    con = sqlite3.connect(path, timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def _version(con):
    try:
        row = con.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
    except sqlite3.DatabaseError:
        return None
    return row[0] if row else None


def _schema_id():
    """Schema plus extraction backend: switching backend (e.g. installing tree-sitter) rebuilds the cache."""
    return f"{SCHEMA_VERSION}:{extract.BACKEND}"


def _remove_db(path):
    for suffix in ("", "-wal", "-shm"):
        if os.path.lexists(path + suffix):
            os.remove(path + suffix)


def connect():
    """Open the index; an outdated or corrupt schema is discarded and recreated (it is only a cache)."""
    path = db_path()
    con = _open(path)
    if _version(con) == _schema_id():
        return con
    con.close()
    _remove_db(path)
    con = _open(path)
    con.executescript(SCHEMA)
    con.execute("INSERT INTO meta VALUES('schema', ?)", (_schema_id(),))
    con.commit()
    return con


@contextlib.contextmanager
def lock(blocking=True):
    fh = open(os.path.join(store_dir(), "index.lock"), "a")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
    except BlockingIOError:
        fh.close()
        yield False
        return
    try:
        yield True
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


def indexable(top, rel, max_bytes):
    if SKIP_DIRS.search("/" + rel) or SKIP_FILES.search(rel) or security.is_sensitive_path(rel):
        return False
    full = os.path.join(top, rel)
    if not security.inside(top, rel) or not os.path.isfile(full):
        return False
    return os.path.getsize(full) <= max_bytes


def _read_text(full):
    with open(full, "rb") as fh:
        data = fh.read()
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


IDENT_PARTS = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")
COMPOUND = re.compile(r"\b\w*[a-z][A-Z]\w*\b")
DUP_LANGS = {"markdown", "config", "other"}


def searchable(text):
    """Text plus camelCase parts, so 'handler' finds 'DataHandlerJson' with a word tokenizer."""
    parts = {p.lower() for word in set(COMPOUND.findall(text)) for p in IDENT_PARTS.findall(word) if len(p) > 1}
    return text + ("\n" + " ".join(sorted(parts)) if parts else "")


def _delete(con, path):
    row = con.execute("SELECT id FROM files WHERE path=?", (path,)).fetchone()
    if not row:
        return
    ids = [r[0] for r in con.execute("SELECT id FROM chunks_t WHERE file_id=?", (row[0],))]
    con.executemany("DELETE FROM fts WHERE rowid=?", [(i,) for i in ids])
    con.execute("DELETE FROM files WHERE id=?", (row[0],))


def _insert_file(con, rel, lang, st, lines, summary):
    cur = con.execute("INSERT INTO files(path, lang, size, mtime_ns, lines, summary) VALUES(?,?,?,?,?,?)",
                      (rel, lang, st.st_size, st.st_mtime_ns, lines, summary))
    return cur.lastrowid


def analyze(job):
    """Pure per-file work, safe to run in a worker process: read, extract, redact, window, chunk."""
    top, rel, cfg = job
    text = _read_text(os.path.join(top, rel))
    if text is None:
        return rel, None
    info = extract.extract(rel, text)
    lines = text.split("\n")
    d = cfg["duplication"]
    chunks = []
    for start in range(0, max(len(lines), 1), STEP):
        body = security.redact("\n".join(lines[start:start + CHUNK]), rel)
        chunks.append((start + 1, min(start + CHUNK, len(lines)), searchable(f"{rel}\n{body}")))
        if start + CHUNK >= len(lines):
            break
    return rel, {
        "lang": info.lang, "lines": len(lines), "summary": security.redact(info.summary, rel),
        "symbols": [(s.name, s.kind, s.parent, s.start, s.end, s.params, s.complexity, security.redact(s.signature, rel)) for s in info.symbols],
        "imports": info.imports,
        "windows": [] if info.lang in DUP_LANGS else extract.windows(text, d),
        "chunks": chunks,
    }


def _write(con, rel, st, a):
    """Single-writer side: store one analyzed file."""
    if a is None:
        _insert_file(con, rel, "binary", st, 0, "")
        return
    fid = _insert_file(con, rel, a["lang"], st, a["lines"], a["summary"])
    con.executemany("INSERT INTO symbols_t VALUES(?,?,?,?,?,?,?,?,?)", [(fid, *s) for s in a["symbols"]])
    con.executemany("INSERT INTO imports_t(file_id, module) VALUES(?,?)", [(fid, m) for m in a["imports"]])
    con.executemany("INSERT INTO windows_t VALUES(?,?,?,?,?)", [(h, fid, s, e, k) for h, s, e, k in a["windows"]])
    for start, end, body in a["chunks"]:
        cur = con.execute("INSERT INTO chunks_t(file_id, start, end) VALUES(?,?,?)", (fid, start, end))
        con.execute("INSERT INTO fts(rowid, body) VALUES(?,?)", (cur.lastrowid, body))


def _analyzed(top, todo, cfg):
    """Yield (rel, analysis) for each path, in parallel when the batch is large enough to pay off."""
    jobs = [(top, rel, cfg) for rel in todo]
    workers = min(os.cpu_count() or 1, 8)
    if len(jobs) < PARALLEL_MIN or workers < 2:
        yield from map(analyze, jobs)
        return
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        yield from pool.map(analyze, jobs, chunksize=16)


def _resolve_imports(con, paths):
    known = set(paths)
    stems = {}
    for p in known:
        stems.setdefault(posixpath.splitext(p)[0], p)
    rows = con.execute("SELECT i.rowid, f.path, i.module FROM imports_t i JOIN files f ON f.id = i.file_id WHERE i.resolved IS NULL").fetchall()
    con.executemany("UPDATE imports_t SET resolved=? WHERE rowid=?", [(_resolve(p, m, known, stems) or "", r) for r, p, m in rows])


def _resolve(importer, module, known, stems):
    base = posixpath.dirname(importer)
    cands = []
    if module.startswith("."):
        if "/" in module:  # js/ts relative path
            cands.append(posixpath.normpath(posixpath.join(base, module)))
        else:  # python relative module
            level = len(module) - len(module.lstrip("."))
            up = base
            for _ in range(level - 1):
                up = posixpath.dirname(up)
            rest = module.lstrip(".").replace(".", "/")
            cands.append(posixpath.join(up, rest) if rest else up)
    else:
        mod = module.replace("::", "/").replace("\\", "/")
        cands += [mod.replace(".", "/"), mod, posixpath.normpath(posixpath.join(base, mod))]
        for prefix in ("crate/", "@/", "~/"):
            if mod.startswith(prefix):
                cands.append("src/" + mod[len(prefix):])
    for c in cands:
        for p in (c, c + "/__init__.py", c + "/index.ts", c + "/index.js", c + "/mod.rs"):
            if p in known:
                return p
        if c in stems:
            return stems[c]
    return None


def update(quiet=True, blocking=True):
    """Incrementally bring the index in line with the working tree. Returns (changed, removed) or None if locked."""
    top, cfg = gitutil.root(), config.load()
    max_bytes = cfg["index"]["max_file_bytes"]
    with lock(blocking) as got:
        if not got:
            return None
        con = connect()
        try:
            paths = [p for p in gitutil.listed_files() if indexable(top, p, max_bytes)]
            have = {p: (s, m) for p, s, m in con.execute("SELECT path, size, mtime_ns FROM files")}
            stats = {rel: os.stat(os.path.join(top, rel)) for rel in paths}
            todo = [rel for rel in paths if have.get(rel) != (stats[rel].st_size, stats[rel].st_mtime_ns)]
            for rel, analysis in _analyzed(top, todo, cfg):
                _delete(con, rel)
                _write(con, rel, stats[rel], analysis)
            changed = len(todo)
            removed = set(have) - set(paths)
            for rel in removed:
                _delete(con, rel)
            if changed or removed:
                con.execute("UPDATE imports_t SET resolved=NULL")
                _resolve_imports(con, paths)
            con.execute("INSERT OR REPLACE INTO meta VALUES('updated', ?)", (str(int(time.time())),))
            con.execute("INSERT OR REPLACE INTO meta VALUES('head', ?)", (gitutil.head() or "",))
            con.commit()
        finally:
            con.close()
    if not quiet:
        print(f"index: {len(paths)} files, {changed} updated, {len(removed)} removed")
    return changed, len(removed)


def rebuild():
    with lock():
        _remove_db(db_path())
    return update(quiet=False)


def exists():
    return gitutil.in_repo() and os.path.isfile(os.path.join(gitutil.git_dir(), "teamflow", "index.sqlite"))


def fts_query(text):
    """Quote every term so user input can never become FTS5 syntax; prefix-match each term."""
    terms = [t for t in re.findall(r"[^\s\"]+", text) if len(t) >= 2]
    return " AND ".join('"' + t.replace('"', '""') + '"*' for t in terms)
