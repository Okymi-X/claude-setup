"""Language-aware extraction: symbols (with line ranges, params, complexity), imports,
a one-line file summary, and normalized line windows for clone detection.
Python uses the stdlib AST; other languages use definition patterns plus brace or
indentation matching. Results are approximate outside Python, by design: fast and dependency-free."""
import ast
import hashlib
import os
import re
import warnings
from dataclasses import dataclass, field

from . import treesitter

EXT_LANG = {
    ".py": "python", ".pyi": "python",
    ".js": "js", ".mjs": "js", ".cjs": "js", ".jsx": "js", ".ts": "js", ".tsx": "js", ".mts": "js", ".cts": "js",
    ".vue": "js", ".svelte": "js", ".astro": "js",
    ".go": "go", ".rs": "rust", ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".scala": "java",
    ".c": "c", ".h": "c", ".cc": "c", ".cpp": "c", ".cxx": "c", ".hpp": "c", ".hh": "c", ".cs": "java",
    ".php": "php", ".swift": "swift", ".dart": "java", ".rb": "ruby", ".lua": "lua",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell",
    ".css": "css", ".scss": "css", ".less": "css", ".html": "html", ".htm": "html",
    ".md": "markdown", ".yaml": "config", ".yml": "config", ".toml": "config", ".json": "config", ".sql": "sql",
}
BACKEND = "tree-sitter" if treesitter.available() else "patterns"
UI_EXT = {".css", ".scss", ".less", ".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}
CONTROL = {"if", "for", "while", "switch", "catch", "return", "function", "else", "do", "try", "sizeof", "new", "throw", "elif", "foreach", "using", "lock"}
ID = r"[A-Za-z_$][\w$]*"

DEFS = {
    "js": [
        ("function", rf"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*({ID})\s*(?:<[^>]*>)?\s*\(([^)]*)"),
        ("class", rf"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+({ID})()"),
        ("function", rf"^\s*(?:export\s+)?(?:const|let|var)\s+({ID})\s*(?::[^=]+)?=\s*(?:async\s+)?(?:function\s*)?\(([^)]*)\)\s*(?::[^=]+)?(?:=>|\{{)"),
        ("method", rf"^\s+(?:(?:public|private|protected|static|readonly|async|override|get|set)\s+)*({ID})\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*(?::\s*[^{{;]+)?\{{\s*$"),
    ],
    "go": [
        ("function", r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*\(([^)]*)"),
        ("type", r"^type\s+([A-Za-z_]\w*)\s+(?:struct|interface)()"),
    ],
    "rust": [
        ("function", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+\"[^\"]*\"\s+)?fn\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\(([^)]*)"),
        ("type", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|union)\s+([A-Za-z_]\w*)()"),
        ("impl", r"^\s*impl(?:<[^>]*>)?\s+(?:[\w:<>]+\s+for\s+)?([A-Za-z_]\w*)()"),
    ],
    "java": [
        ("class", r"^\s*(?:(?:public|private|protected|internal|abstract|final|sealed|static|partial|data|open)\s+)*(?:class|interface|enum|record|struct)\s+([A-Za-z_]\w*)()"),
        ("method", r"^\s*(?:(?:public|private|protected|internal|static|final|abstract|synchronized|override|virtual|async|native)\s+)*[\w<>\[\],.?]+\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:throws\s+[\w., ]+)?\s*\{?\s*$"),
    ],
    "kotlin": [
        ("class", r"^\s*(?:(?:public|private|internal|abstract|open|data|sealed|enum)\s+)*(?:class|interface|object)\s+([A-Za-z_]\w*)()"),
        ("function", r"^\s*(?:(?:public|private|internal|override|suspend|inline|open)\s+)*fun\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?([A-Za-z_]\w*)\s*\(([^)]*)"),
    ],
    "c": [
        ("type", r"^\s*(?:typedef\s+)?(?:struct|class|enum|union)\s+([A-Za-z_]\w*)\s*(?::[^{]*)?\{?\s*$()"),
        ("function", r"^(?:[\w:*&<>,]+\s+)+\**&?([A-Za-z_][\w:~]*)\s*\(([^;{)]*)\)\s*(?:const)?\s*(?:noexcept)?\s*\{?\s*$"),
    ],
    "php": [
        ("class", r"^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait|enum)\s+([A-Za-z_]\w*)()"),
        ("function", r"^\s*(?:(?:public|private|protected|static|abstract|final)\s+)*function\s+&?([A-Za-z_]\w*)\s*\(([^)]*)"),
    ],
    "swift": [
        ("class", r"^\s*(?:(?:public|private|internal|open|final)\s+)*(?:class|struct|enum|protocol|extension|actor)\s+([A-Za-z_]\w*)()"),
        ("function", r"^\s*(?:(?:public|private|internal|open|static|override|mutating|@\w+)\s+)*func\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\(([^)]*)"),
    ],
    "ruby": [
        ("class", r"^\s*(?:class|module)\s+([A-Z]\w*)()"),
        ("function", r"^\s*def\s+(?:self\.)?([A-Za-z_]\w*[?!]?)\s*\(?([^)\n]*)"),
    ],
    "lua": [("function", r"^\s*(?:local\s+)?function\s+([\w.:]+)\s*\(([^)]*)")],
    "shell": [("function", r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*(?:\(\s*\))\s*\{?\s*$()")],
}
DEFS = {lang: [(k, re.compile(rx)) for k, rx in rules] for lang, rules in DEFS.items()}
IMPORTS = {
    "js": re.compile(r"""(?:import\s+(?:[^'";]+?\s+from\s+)?|require\(\s*|import\(\s*|export\s+[^'";]*?from\s+)['"]([^'"]+)['"]"""),
    "go": re.compile(r'^\s*(?:import\s+)?(?:[\w.]+\s+)?"([\w./-]+)"\s*$', re.M),
    "rust": re.compile(r"^\s*(?:pub\s+)?(?:use|mod)\s+([\w:]+)", re.M),
    "java": re.compile(r"^\s*(?:import|using)\s+(?:static\s+)?([\w.]+)", re.M),
    "kotlin": re.compile(r"^\s*import\s+([\w.]+)", re.M),
    "c": re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.M),
    "php": re.compile(r"""^\s*(?:use\s+([\w\\]+)|(?:require|include)(?:_once)?\s*\(?\s*['"]([^'"]+)['"])""", re.M),
    "swift": re.compile(r"^\s*import\s+(\w+)", re.M),
    "ruby": re.compile(r"""^\s*require(?:_relative)?\s+['"]([^'"]+)['"]""", re.M),
    "lua": re.compile(r"""require\s*\(?\s*['"]([^'"]+)['"]"""),
    "shell": re.compile(r"""^\s*(?:source|\.)\s+['"]?([^\s'"]+)""", re.M),
}
BRANCH = re.compile(r"\b(if|for|foreach|while|case|catch|except|elif|elsif|guard|when)\b|&&|\|\||\?\?|\?(?=[^.:?\]])")
COMMENT_START = ("#", "//", "/*", "*", "--", "<!--", ";")
LICENSE = re.compile(r"(?i)copyright|license|spdx|all rights reserved|^(pragma|ifndef|ifdef|define|endif|include|if defined)\b|^-\*-|^!/|eslint|prettier|@ts-|noqa|pylint|type: ignore")
IMPORT_LINE = re.compile(r"^\s*(import|from\s+\S+\s+import|#\s*include|using|use|require|package|export\s+\*\s+from)\b")
PUNCT_ONLY = re.compile(r"^[\s{}()\[\];,.:]*$")


@dataclass
class Symbol:
    name: str
    kind: str
    start: int
    end: int
    params: int = 0
    complexity: int = 1
    signature: str = ""
    parent: str = ""


@dataclass
class FileInfo:
    lang: str
    symbols: list = field(default_factory=list)
    imports: list = field(default_factory=list)
    summary: str = ""


def language(path):
    return EXT_LANG.get(os.path.splitext(path)[1].lower(), "other")


def is_ui(path):
    return os.path.splitext(path)[1].lower() in UI_EXT


def is_test(path):
    p = path.lower()
    return bool(re.search(r"(^|/)(tests?|spec|__tests__|fixtures?|testdata)(/|$)|(_test|\.test|\.spec|_spec)\.[a-z]+$|(^|/)test_[^/]+$", p))


def extract(path, text):
    lang = language(path)
    if lang == "python":
        try:
            return _python(text)
        except (SyntaxError, ValueError, RecursionError):
            pass
    lines = text.split("\n")
    info = FileInfo(lang=lang, summary=_summary(lines))
    exact = treesitter.symbols(path, text, Symbol)
    if exact is not None:
        info.symbols = exact
        _assign_parents(exact)
    elif lang in DEFS:
        info.symbols = _generic_symbols(lang, lines)
    rx = IMPORTS.get(lang)
    if rx:
        info.imports = sorted({next(g for g in m.groups() if g) for m in rx.finditer(text) if any(m.groups())})
    return info


# ---------------------------------------------------------------- python
class _Complexity(ast.NodeVisitor):
    def __init__(self):
        self.n = 1

    def generic_visit(self, node):
        if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler, ast.Assert, ast.match_case)):
            self.n += 1
        elif isinstance(node, ast.BoolOp):
            self.n += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            self.n += 1 + len(node.ifs)
        super().generic_visit(node)


def _python(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # invalid escapes etc. in the indexed code are not our concern
        tree = ast.parse(text)
    info = FileInfo(lang="python")
    doc = ast.get_docstring(tree)
    info.summary = doc.strip().split("\n")[0][:160] if doc else _summary(text.split("\n"))

    def walk(body, parent):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                a = node.args
                names = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs]
                params = len([n for n in names if n not in ("self", "cls")]) + bool(a.vararg) + bool(a.kwarg)
                cx = _Complexity()
                cx.visit(node)
                info.symbols.append(Symbol(node.name, "method" if parent else "function", node.lineno, node.end_lineno,
                                           params, cx.n, f"def {node.name}({', '.join(names)})", parent))
                walk(node.body, node.name)
            elif isinstance(node, ast.ClassDef):
                info.symbols.append(Symbol(node.name, "class", node.lineno, node.end_lineno, signature=f"class {node.name}", parent=parent))
                walk(node.body, node.name)
            elif isinstance(node, ast.Import):
                info.imports += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                info.imports.append("." * node.level + (node.module or ""))
            elif isinstance(node, (ast.If, ast.Try, ast.With)):
                walk(getattr(node, "body", []) + getattr(node, "orelse", []), parent)
    walk(tree.body, "")
    info.imports = sorted(set(info.imports))
    return info


# ---------------------------------------------------------------- other languages
def _strip_strings(line):
    s = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`', '""', line)
    return s.split("//", 1)[0]


def _brace_end(lines, start):
    depth, opened, in_block = 0, False, False
    for i in range(start, min(len(lines), start + 5000)):
        s = _strip_strings(lines[i])
        if in_block:
            if "*/" not in s:
                continue
            s, in_block = s.split("*/", 1)[1], False
        if "/*" in s and "*/" not in s.split("/*", 1)[1]:
            s, in_block = s.split("/*", 1)[0], True
        for ch in s:
            if ch == "{":
                depth, opened = depth + 1, True
            elif ch == "}":
                depth -= 1
                if opened and depth <= 0:
                    return i + 1
        if not opened and i - start >= 3:
            return start + 1
        if not opened and s.rstrip().endswith(";"):
            return i + 1
    return start + 1


def _end_keyword(lines, start):
    """Ruby/Lua: the matching `end` at the definition's indentation."""
    base = len(lines[start]) - len(lines[start].lstrip())
    for i in range(start + 1, len(lines)):
        l = lines[i]
        if l.strip() and len(l) - len(l.lstrip()) <= base:
            return i + 1 if l.strip() == "end" else i
    return len(lines)


def _match_def(lang, line):
    for kind, rx in DEFS[lang]:
        m = rx.match(line)
        if m and m.group(1) not in CONTROL:
            return kind, m
    return None, None


def _param_count(params):
    skip = ("self", "&self", "&mut self", "this", "void")
    return len([p for p in re.split(r",(?![^<>]*>)", params) if p.strip() and p.strip() not in skip])


def _assign_parents(symbols):
    containers = [p for p in symbols if p.kind in ("class", "type", "impl")]
    for s in (x for x in symbols if not x.parent):
        for p in containers:
            if p is not s and p.start < s.start <= p.end:
                s.parent = p.name


def _generic_symbols(lang, lines):
    out = []
    for i, line in enumerate(lines):
        kind, m = _match_def(lang, line)
        if not kind:
            continue
        end = _end_keyword(lines, i) if lang in ("ruby", "lua") else _brace_end(lines, i)
        callable_ = kind in ("function", "method")
        body = _strip_strings("\n".join(lines[i:end])) if callable_ else ""
        qualifier, _, name = m.group(1).rpartition("::")
        out.append(Symbol(name, kind, i + 1, max(end, i + 1), _param_count(m.group(2) or ""),
                          1 + len(BRANCH.findall(body)), line.strip()[:160], qualifier.split("::")[-1]))
    _assign_parents(out)
    return out


def _summary(lines):
    block = []
    for line in lines[:40]:
        s = line.strip()
        if not s or s.startswith("#!"):
            if block:
                break
            continue
        if s.startswith(COMMENT_START) or s.startswith(('"""', "'''")):
            t = s.lstrip("#/*-!<; \"'").rstrip("*/-> \"'").strip()
            if t and not LICENSE.search(t):
                block.append(t)
            if len(block) >= 2:
                break
        elif block or not s.startswith(("package", "import", "use ", "<?php", "'use", '"use')):
            break
    return " ".join(block)[:160]


# ---------------------------------------------------------------- clone detection
def significant_lines(text):
    """[(line_no, normalized)] skipping blanks, comments, imports and punctuation-only lines."""
    out = []
    for n, raw in enumerate(text.split("\n"), 1):
        s = raw.strip()
        if not s or PUNCT_ONLY.match(s) or s.startswith(COMMENT_START) or IMPORT_LINE.match(s):
            continue
        out.append((n, re.sub(r"\s+", " ", s)))
    return out


KEYWORDS = frozenset("""
if else elif for while do switch case default break continue return yield await async def class function func fn
const let var val new delete this self super true false null none nil undefined import from export package use
public private protected static final abstract override virtual void int long float double bool boolean char string
str byte struct enum interface trait impl type try catch except finally throw throws raise with as in is not and or
match when where lambda pass go defer select chan map mut ref pub crate mod unsafe extern sizeof typeof instanceof
""".split())
STRINGS = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`')
NUMBERS = re.compile(r"\b\d[\d_.xXa-fA-F]*\b")
IDENTS = re.compile(r"[A-Za-z_$][\w$]*")


def shape(line):
    """A line's structure with names and values erased: catches copies with renamed identifiers."""
    line = NUMBERS.sub("0", STRINGS.sub('""', line))
    return IDENTS.sub(lambda m: m.group(0) if m.group(0) in KEYWORDS else "I", line)


def _hash(chunk):
    return int.from_bytes(hashlib.blake2b("\n".join(chunk).encode(), digest_size=8).digest(), "big", signed=True)


def _sliding(sig, size, keep):
    for i in range(len(sig) - size + 1):
        chunk = [s for _, s in sig[i:i + size]]
        if keep(chunk):
            yield _hash(chunk), sig[i][0], sig[i + size - 1][0]


def windows(text, cfg):
    """[(hash64, first_line, last_line, kind)]: kind 0 = exact copy, 1 = same shape with renamed names/values."""
    sig = significant_lines(text)
    size, min_chars = cfg["window"], cfg["min_chars"]
    exact = _sliding(sig, size, lambda c: len("\n".join(c)) >= min_chars and len(set(c)) >= max(3, size // 2))
    shaped = [(n, shape(s)) for n, s in sig]
    rsize, distinct = cfg["renamed_window"], cfg["renamed_min_distinct"]
    renamed = _sliding(shaped, rsize, lambda c: len(set(c)) >= distinct and len("\n".join(c)) >= min_chars // 2)
    return [(h, a, b, 0) for h, a, b in exact] + [(h, a, b, 1) for h, a, b in renamed]
