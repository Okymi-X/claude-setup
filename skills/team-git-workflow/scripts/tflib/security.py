"""Secret detection and redaction, sensitive-path policy, private storage, emoji detection."""
import json
import math
import os
import re
import shutil
import stat
import subprocess
import tempfile

# Vendor formats: unambiguous, always an error outside tests.
STRICT = [
    ("aws-access-key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("openai-anthropic-key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}")),
    ("stripe-live-key", re.compile(r"\b[rs]k_live_[A-Za-z0-9]{16,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("url-credentials", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:([^/\s:@]{6,})@")),
]

# name = value assignments where the name says "secret".
GENERIC = re.compile(
    r"(?i)\b([a-z0-9_.-]*(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|token|private[_-]?key|client[_-]?secret)[a-z0-9_]*)"
    r"[\"']?\s*(?::=|=>|[:=])\s*(?P<q>[\"'`]?)(?P<val>[^\s\"'`;,)}\]]+)(?P=q)"
)
PLACEHOLDER = re.compile(
    r"(?i)^(<.*>|\$\{?.*|\{\{.*|%\(.*|\*+|x+|\.+|-+|null|none|nil|true|false|undefined|"
    r".*(example|sample|dummy|fake|changeme|change_me|placeholder|your[_-]|redacted|mock|test|todo|xxx).*)$"
)
REFERENCE = re.compile(
    r"(?i)^(process\.env|os\.environ|os\.getenv|getenv|env\(|config\.|settings\.|self\.|this\.|req\.|request\.|args\.|params\.|props\.|ctx\.)"
)
CONFIG_EXT = (".env", ".ini", ".cfg", ".conf", ".toml", ".yaml", ".yml", ".properties", ".json")

SENSITIVE_PATH = re.compile(
    r"(?i)(^|/)(\.env(\.(?!example$|sample$|template$|dist$)[^/]*)?|[^/]*\.(pem|key|p12|pfx|jks|keystore|kdbx|ovpn|tfstate|tfstate\.backup|gpg|asc)"
    r"|id_(rsa|dsa|ecdsa|ed25519)(\.pub)?|credentials(\.[a-z]+)?|secrets?\.(ya?ml|json|toml|env)|\.npmrc|\.pypirc|\.netrc|\.git-credentials|kubeconfig|htpasswd)$"
)
EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")


def entropy(s):
    if not s:
        return 0.0
    counts = {c: s.count(c) for c in set(s)}
    return -sum(n / len(s) * math.log2(n / len(s)) for n in counts.values())


def _generic_hits(line, path):
    for m in GENERIC.finditer(line):
        val, quoted = m.group("val"), bool(m.group("q"))
        if len(val) < 8 or PLACEHOLDER.match(val) or REFERENCE.match(val):
            continue
        if not quoted and not path.endswith(CONFIG_EXT) and not os.path.basename(path).startswith(".env"):
            continue  # unquoted value in code is an identifier or expression, not a literal
        if entropy(val) < 2.5:
            continue
        yield m.span("val")


def find_secrets(line, path=""):
    """[(rule, (start, end))] for every secret-looking value on the line."""
    hits = [(name, m.span()) for name, rx in STRICT for m in rx.finditer(line)]
    hits += [("hardcoded-credential", span) for span in _generic_hits(line, path)]
    return hits


def redact(text, path=""):
    out = []
    for line in text.split("\n"):
        for _, (a, b) in sorted(find_secrets(line, path), key=lambda h: -h[1][0]):
            line = line[:a] + "[REDACTED]" + line[b:]
        out.append(line)
    return "\n".join(out)


def is_sensitive_path(path):
    return bool(SENSITIVE_PATH.search(path))


def inside(top, path):
    real_top = os.path.realpath(top)
    real = os.path.realpath(os.path.join(top, path))
    return real == real_top or real.startswith(real_top + os.sep)


def private_dir(path):
    """Create (or tighten) a directory only the current user can read."""
    os.makedirs(path, mode=0o700, exist_ok=True)
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise PermissionError(f"refusing to use {path}: not a real directory")
    os.chmod(path, 0o700)
    return path


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def gitleaks_range(top, rev_range):
    """Findings from gitleaks over a commit range, or None when gitleaks is unavailable."""
    if not shutil.which("gitleaks"):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "r.json")
        r = subprocess.run(
            ["gitleaks", "git", "--no-banner", "--redact", "--exit-code", "0", "--log-opts", rev_range,
             "--report-format", "json", "--report-path", report, top],
            capture_output=True, text=True, timeout=120,
        )
        if r.returncode != 0 or not os.path.exists(report):
            return None
        with open(report, encoding="utf-8") as fh:
            data = json.load(fh) or []
    return [(d.get("File", ""), int(d.get("StartLine", 0)), d.get("RuleID", "secret")) for d in data]
