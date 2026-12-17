#!/usr/bin/env python3
"""Build a searchable index of every installed skill, enabled or not.

Scans ~/.agents/skills (canonical store), ~/.claude/skills and ~/.codex/skills,
and writes index.tsv next to this script's parent (the skill dir):
  name  claude  codex  source  path  description
claude/codex = 'on' if the skill is linked/present in that agent's skills dir.
Run with --check to only report problems (exit 1 if any).
"""
import os
import re
import sys

H = os.path.expanduser
STORE = H("~/.agents/skills")
AGENTS = {"claude": H("~/.claude/skills"), "codex": H("~/.codex/skills")}
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(SKILL_DIR, "index.tsv")
FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


def frontmatter(path):
    try:
        text = open(os.path.join(path, "SKILL.md"), encoding="utf-8", errors="replace").read()
    except OSError:
        return None, None
    m = FM.match(text)
    if not m:
        return None, None
    fm = m.group(1)
    name = re.search(r"^name:\s*[\"']?([^\"'\n]+)", fm, re.M)
    desc = re.search(r"^description:\s*(.*(?:\n[ \t]+.*)*)", fm, re.M)
    d = desc.group(1) if desc else ""
    d = re.sub(r"^[|>][-+]?\s*", "", d.strip())
    d = " ".join(d.split()).strip("\"'")
    return (name.group(1).strip() if name else None), d


def sources():
    src = {}
    sdir = os.path.join(STORE, ".sources")
    if os.path.isdir(sdir):
        for f in sorted(os.listdir(sdir)):
            label = f.rsplit(".", 1)[0]
            for line in open(os.path.join(sdir, f), encoding="utf-8"):
                if line.strip():
                    src[line.strip()] = label
    return src


def main():
    check = "--check" in sys.argv
    src = sources()
    entries, problems = {}, []
    roots = [STORE] + list(AGENTS.values())
    for root in roots:
        if not os.path.isdir(root):
            continue
        for e in sorted(os.listdir(root)):
            if e.startswith(".") or e == "synced":
                continue
            p = os.path.join(root, e)
            if os.path.islink(p) and not os.path.exists(p):
                problems.append(f"broken link: {p} -> {os.readlink(p)}")
                continue
            if not os.path.isdir(p):
                continue
            real = os.path.realpath(p)
            name, desc = frontmatter(real)
            if not name:
                problems.append(f"missing/invalid SKILL.md frontmatter: {p}")
                continue
            if name not in entries:
                entries[name] = {"path": real, "desc": desc, "dirs": set()}
            entries[name]["dirs"].add(root)
            if not desc:
                problems.append(f"empty description: {p}")
    rows = []
    for name in sorted(entries):
        e = entries[name]
        on = {a: ("on" if AGENTS[a] in e["dirs"] else "off") for a in AGENTS}
        source = src.get(name) or src.get(os.path.basename(e["path"])) or (
            "omarchy" if e["path"].startswith("/usr/share/omarchy") else "core")
        rows.append([name, on["claude"], on["codex"], source, e["path"], e["desc"].replace("\t", " ")])
    if problems:
        print("\n".join(problems), file=sys.stderr)
    if check:
        sys.exit(1 if problems else 0)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("name\tclaude\tcodex\tsource\tpath\tdescription\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    on_c = sum(r[1] == "on" for r in rows)
    print(f"indexed {len(rows)} skills ({on_c} enabled in Claude) -> {OUT}")


if __name__ == "__main__":
    main()
